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
2. **Validation & Future Path:**  
   Benchmark this exact `pgvector` + `tsvector` RRF pipeline on the 375,580-trial `trec_ct_2021` corpus inside an isolated Postgres container (`Task 4c`) against production `dense` and the offline `bm25_dedup_stop` RRF harness. If missing IDF in `ts_rank_cd` materially trails `bm25_dedup_stop` RRF on test topics, either compute IDF-weighted query weights in Postgres (`pg_stat` / vocabulary table) or migrate to ParadeDB `pg_search` before flipping `RETRIEVAL_MODE` default from `"dense"` to `"hybrid"`.
