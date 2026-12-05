# MedMatch Stage-1 Retrieval Architecture & Hybrid Retrieval Design

## 1. Current Production Retrieval Architecture (`RETRIEVAL_MODE=dense`)

Production retrieval is a **single-stage dense semantic search** over `all-MiniLM-L6-v2` (384-d) embeddings backed by PostgreSQL + `pgvector`:

1. **Configuration & Request Bounds:**
   - `TOP_K_RESULTS = 5` (`ge=1, le=100`) — [settings.py](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/config/settings.py#L187-L191).
   - `SIMILARITY_THRESHOLD = 0.75` (`ge=0.0, le=2.0`, maximum accepted cosine distance `1 - cosine_similarity`) — [settings.py](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/config/settings.py#L193-L201).
   - API schema `MatchingRequest.limit` defaults to `settings.TOP_K_RESULTS` (`5`, clamped `[1, 100]`) — [matching.py](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/api/routes/matching.py#L39-L45); `/search` (`matching.py:93-97`) calls `find_matching_criteria`, and `/evaluate` (`matching.py:131-137`) calls `evaluate_eligibility`.
   - Service methods `find_matching_criteria` ([matching_service.py](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/services/matching_service.py#L545-L608)) and `evaluate_eligibility` ([matching_service.py](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/services/matching_service.py#L629-L680), default `limit: int = 10`) clamp `limit = max(1, min(limit, 100))` at lines `260`, `565-568`, and `648-651`.

2. **Service Orchestration & Post-Retrieval Threshold:**
   - `_retrieve_matching_criteria` ([matching_service.py](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/services/matching_service.py#L247-L317)) checks Redis (`CacheKeys.retrieval`, lines `262-279`), encodes `patient_note` via `EmbeddingService.generate_embedding` (lines `290-294`), calls `MatchingRepository.find_similar_criteria(...)` (lines `296-302`), and filters candidate rows by `criterion["distance"] <= settings.SIMILARITY_THRESHOLD` (lines `304-309`).

3. **SQL Queries in `MatchingRepository.find_similar_criteria` ([matching_repository.py](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/repositories/matching_repository.py#L25-L156)):**
   - **Trial-level query (`ranked_trials` CTE, lines `49-83`):** Joins `trials t` with `trial_embeddings te` (`te.trial_id = t.id`), filters by tenant (`t.hospital_id = :hospital_id`) and criteria existence (`EXISTS (SELECT 1 FROM trial_criteria tc WHERE tc.trial_id = t.id)`), orders by `te.embedding <=> CAST(:embedding AS vector) ASC, t.id ASC`, and caps at `LIMIT :trial_limit`.
   - **Criterion-level query (`ranked_criteria` CTE + outer `SELECT`, lines `85-139`):** Joins `ranked_trials rt` with `trial_criteria tc` and `criteria_embeddings ce`, assigns `ROW_NUMBER() OVER (PARTITION BY rt.trial_id ORDER BY ce.embedding <=> CAST(:embedding AS vector) ASC, tc.id ASC) AS criterion_rank`, and returns `WHERE criterion_rank = 1` (one closest representative criterion per trial for `/search`; `/evaluate` later loads all criteria for `expected_trial_ids` via `_get_complete_trial_criteria` at `matching_service.py:457-529`).

---

## 2. Lexical Retrieval Options for Production Hybrid (`BM25/Lexical + Dense RRF`)

Benchmark evaluation on `trec_ct_2021` (375,580 trials) and `trec_ct_2022` (375,580 trials) demonstrated that pure MiniLM dense retrieval underperforms hybrid lexical + dense RRF (`0.3657` vs `0.4768` test `nDCG@10` on TREC 2021; `0.4356` vs `0.5243` on TREC 2022), largely because raw narrative case notes dilute exact medical terms unless query terms are deduplicated and clinical stopwords are stripped.

> **Important Technical Distinction — `ts_rank` / `ts_rank_cd` is NOT BM25:**  
> PostgreSQL full-text ranking functions (`ts_rank`, `ts_rank_cd`) compute **query-term overlap and cover density within a single document**. Unlike Okapi BM25 (`BM25Index`), standard `tsvector` ranking does **not** track inverse document frequency ($\text{IDF}$) across the corpus (`df(t)`), nor does it apply saturating term-frequency scaling ($k_1$) against corpus-mean document length ($\text{avgdl}$, $b$). Concretely, a rare mutation token (`EGFR`, `L858R`) and a common word (`therapy`) carry identical weight unless the query filters high-noise terms upstream.

| Option | Scoring / Semantics | Tenant Isolation (`hospital_id`) | Ops / Infra Complexity | Key Trade-offs |
|---|---|---|---|---|
| **1. Postgres `tsvector` + GIN + OR `tsquery` (`ts_rank_cd`)** | Term-cover density (`ts_rank_cd` with length normalization); **not true BM25 (no IDF)** | Native SQL `WHERE t.hospital_id = :hospital_id` inside GIN-backed query | Minimal: standard Postgres 17 Alembic column + GIN index; zero extra containers or extensions | Transactional consistency on trial CRUD; works cleanly with shared clinical stopword/dedup preprocessing; lacks IDF weighting between rare biomarkers and common medical terms |
| **2. ParadeDB `pg_search` (Tantivy BM25)** | Exact Okapi BM25 + IDF + configurable analyzers inside Postgres SQL | Native SQL predicate pushdown on `hospital_id` | High: requires replacing `pgvector/pgvector:pg17` with ParadeDB image/extension across local Docker, CI, K8s, and managed Postgres | Best in-database ranking fidelity, but adds custom extension upgrade/cloud compatibility risk |
| **3. In-process Python `BM25Index`** | Exact `bm25_dedup_stop` BM25 + IDF + length norm | Must filter per `hospital_id` or maintain per-tenant partitions in RAM | High: ~8 GB RAM per 375k trials per FastAPI/Celery worker + stale index across multi-worker pods | Unsuitable for horizontally scaled stateless API workers and live trial mutations |

---

## 3. Recommendation

1. **Immediate Production Implementation (`RETRIEVAL_MODE=dense|hybrid`, default `dense`):**  
   Adopt **Option 1** behind a feature flag (`RETRIEVAL_MODE`, default `"dense"` to preserve existing behavior):
   - Add `trials.search_vector TSVECTOR` with a GIN index (`ix_trials_search_vector`).
   - Extract clinical tokenization, extended stopwords, and term deduplication (`preprocess_query_tokens`) into a single shared module imported by both `evaluation/` and `services/ai-service/`.
   - Build a sanitized OR `tsquery` (`t1 | t2 | ...`) over those preprocessed terms, score candidate trials within `t.hospital_id = :hospital_id` via `ts_rank_cd(..., 32)` (cover density + length normalization), retrieve top-`K` dense + top-`K` lexical pools (each scoped to `hospital_id` and `EXISTS (trial_criteria)`), and fuse with Reciprocal Rank Fusion (`1 / (60 + rank)`), with automatic fallback to `dense` if the lexical query fails.
2. **Validation & Empirical SQL BM25 Revision:**  
   Benchmarking the initial `ts_rank_cd(..., 32)` OR-query on the 375,580-trial `trec_ct_2021` corpus showed `13.76s–67s+` per query across ~194k OR-matched rows and weak ranking without IDF (`0.1110–0.1718` dev lexical `nDCG@10`). Accordingly, [MatchingRepository.find_lexical_trials](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/repositories/matching_repository.py) was updated to prune high-frequency lexemes via `pg_stats.most_common_elems` + a bounded `DF_CAP=3000` GIN probe over top-18 non-numeric rare lexemes and compute BM25 over `unnest(t.search_vector)`, while `RETRIEVAL_MODE` default remains `"dense"`.

---

## 4. Production-Fidelity Notes: Ingestion Text, Key Disambiguation, and Lexical Differences

1. **Trial Embedding Text — Production Ingestion vs Benchmark Harness:**
   - **Production ingestion path:** [TrialService._build_trial_embedding_text](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/services/trial_service.py#L68-L104) (called from `create_trial` at [L204-L211](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/services/trial_service.py#L204-L211), `update_trial` at [L289-L296](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/services/trial_service.py#L289-L296), and PDF ingestion at [L553-L565](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/services/trial_service.py#L553-L565), plus `_build_trial_embedding_from_model` at [L106-L126](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/services/trial_service.py#L106-L126)) formats newline-joined labeled fields:
     `Title: ...`, `Condition: ...`, `Summary: ...`, `Phase: ...`, `Status: ...`, plus optional `Inclusion criteria: ...` and `Exclusion criteria: ...`.
   - **Benchmark harness text projection:** [BenchmarkTrial.EMBEDDED_FIELDS and full_text()](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/evaluation/benchmarks/models.py#L203-L220) (embedded by [DenseCorpusRetriever](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/evaluation/benchmarks/retrievers.py#L270-L310)) joins `[title, condition, phase, brief_summary, eligibility_text]` with single spaces — **without** field prefixes (`Title:`, `Condition:`, `Summary:`, `Phase:`, `Status:`), **placing `phase` before `brief_summary`**, and **omitting `status`**.
   - **Empirical cosine fidelity (`n = 2,000` random TREC CT 2021 trials, seed 42, CPU):** Comparing vectors produced via `_build_trial_embedding_text` + `EmbeddingModel` against the cached harness vectors yields **`mean = 0.9882`**, **`p5 = 0.9764`** (`p50 = 0.9906`, `min = 0.7270`, `max = 0.9979`; source: [production_vs_harness_embedding_fidelity.json](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/evaluation/results/production_vs_harness_embedding_fidelity.json)).
2. **Duplicate `(title, condition, phase)` Key Disambiguation on Load:**
   - The `trials` table enforces `uq_trials_hospital_title_condition_phase (hospital_id, title, condition, phase)`. Across all `375,580` TREC CT 2021 trials, `1,089` `(title[:500], condition[:255], phase[:100])` keys collide (`2,069` extra rows).
   - Isolated Postgres eval loaders preserve the schema constraint without dropping rows by appending ` [{nct_id}]` to colliding titles only (`raw_title[: 500 - len(nct_id) - 3] + " [" + nct_id + "]"`), adding one `NCT...` token absent from patient queries.
3. **Production SQL BM25 vs In-Memory `CorpusBM25Retriever`:**
   - In-memory [CorpusBM25Retriever](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/evaluation/benchmarks/retrievers.py#L43-L100) indexes `BenchmarkTrial.full_text()` (**including** `eligibility_text`) and scores all deduplicated/stopword-filtered tokens with exact corpus IDF and document lengths.
   - Production [find_lexical_trials](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/repositories/matching_repository.py) queries `trials.search_vector` (triggered on `title, condition, brief_summary, phase, status` only — omitting `trial_criteria`), filters out pure numbers and `<2`-char tokens, stems with PostgreSQL `'english'`, prunes common terms via `pg_stats.most_common_elems` + `DF_CAP=3000` over top-18 rarest lexemes, and normalizes document length against a fixed `avgdl = 70.0` constant. On 30 dev topics, excluding `eligibility_text` alone explained `-0.0817` `nDCG@10` (`0.4354 -> 0.3537`), accounting for the `-0.0536` `nDCG@10` difference between production hybrid (`0.4232`) and in-memory `hybrid_rrf_dedup_stop` (`0.4768`).

---

## 5. Deployment notes (pgvector HNSW Build Memory & Runtime Iterative Scan)

1. **PostgreSQL Shared Memory (`shm_size`) & Parallel HNSW Index Builds:**
   - Building `ix_trial_embeddings_embedding_hnsw` (`m=16`, `ef_construction=64`, ~`733 MB` at `375,580` rows) allocates parallel maintenance shared-memory segments bounded by `maintenance_work_mem`. Under Docker's default `64 MB` `/dev/shm`, `CREATE INDEX ... USING hnsw` can fail with `DiskFull: could not resize shared memory segment ... No space left on device`.
   - [docker-compose.yml](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/docker-compose.yml) sets `shm_size: 1gb` on `postgres`. For large backfills on memory-constrained hosts, keep `shm_size >= maintenance_work_mem` (e.g., `1gb`–`2gb`) or run index builds with `max_parallel_maintenance_workers = 0` so `maintenance_work_mem` uses backend private memory instead of `/dev/shm`.
2. **Runtime `hnsw.ef_search` and Filtered `hnsw.iterative_scan`:**
   - [settings.py](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/config/settings.py) defaults `HNSW_EF_SEARCH = 100` (`RETRIEVAL_MODE` default remains `"dense"`) and `HNSW_ITERATIVE_SCAN = "relaxed_order"`.
   - [MatchingRepository._maybe_apply_hnsw_search_settings](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/repositories/matching_repository.py) sets transaction-local `hnsw.ef_search = max(HNSW_EF_SEARCH, limit, 1)` whenever an HNSW index exists on `trial_embeddings` (preventing result truncation when `limit > ef_search`) and sets `hnsw.iterative_scan` whenever a `hospital_id` filter is active and `pg_extension.extversion >= 0.8` (`pgvector >= 0.8.0` required; older versions skip `iterative_scan` safely). Without `iterative_scan`, selective `hospital_id` post-filtering (e.g., a 2% tenant) truncates top-100 results down to `<1` row on average.

## Evidence grounding metrics

The AI service exports cumulative `medmatch_ai_evidence_grounded_total` and `medmatch_ai_evidence_dropped_total` counters. Compute the observed grounding rate as:

```text
grounded / (grounded + dropped)
```

Missing, too-short, non-matching, or saved-note provenance failures count as dropped. The counters have no patient or hospital labels.
