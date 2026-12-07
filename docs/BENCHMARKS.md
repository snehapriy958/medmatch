# MedMatch Retrieval & Eligibility Benchmark Overview

This document summarizes the empirical evaluation reported in [`evaluation/results/RESULTS.md`](../evaluation/results/RESULTS.md) and [`evaluation/README.md`](../evaluation/README.md). Original benchmark JSON artifacts under `evaluation/results/` remain unmodified.

> **Important Scope & Reproducibility Disclosure:**  
> The full public collections (**375,580** TREC CT trials, topics, and qrels; **204,855** SIGIR 2016 trials) and paid-provider LLM disk caches are **not committed to Git** and were **not** re-run end-to-end during Phase 5 or Phase 6. Large-corpus results below are verified against committed JSON artifacts, while loader/metric unit tests (`tests/evaluation/`, `52 passed`), tiny-fixture execution (`evaluation/fixtures/benchmark_tiny/`), and HNSW runtime settings (`HNSW_EF_SEARCH=100`, `HNSW_ITERATIVE_SCAN=relaxed_order`) were verified directly in code and tests.

---

## 1. Benchmark Datasets & Dev/Test Splits

| Dataset | Corpus Size | Total Topics | Dev Split | Held-Out Test Split | Seed & Split Artifact | Primary Relevance Definition |
|---|---|---|---|---|---|---|
| **TREC CT 2021** | `375,580` | `75` | `30` | **`45`** | `seed=42` ([`trec_ct_2021_split_seed42.json`](../evaluation/splits/trec_ct_2021_split_seed42.json)) | `qrel >= 2` (`Eligible`); linear graded `{0, 1, 2}` for `nDCG@10` |
| **TREC CT 2022** | `375,580` | `50` | `20` | **`30`** | `seed=42` ([`trec_ct_2022_split_seed42.json`](../evaluation/splits/trec_ct_2022_split_seed42.json)) | `qrel >= 2` (`Eligible`); linear graded `{0, 1, 2}` for `nDCG@10` |
| **SIGIR 2016 (v1 / v4)** | `204,855` | `60` (`51`/`59` w/ qrels) | `24` | **`36`** (`30` w/ qrels in v1) | `seed=42` ([`sigir_2016_split_seed42.json`](../evaluation/splits/sigir_2016_split_seed42.json)) | `qrel >= 1` (`Consider` / `Highly likely`) |

Development topics (`dev`) were used strictly for threshold sweeps, BM25 query preprocessing selection, SQL BM25 gap diagnosis, and cross-encoder cutoff selection. Reported evaluation scores use held-out `test` topics only.

---

## 2. Retrieval Results (TREC CT 2021 Held-Out Test Split, `n = 45`, `375,580` Trials)

### A. In-Memory Evaluation Harness vs Production PostgreSQL (`MatchingService`)

| Environment | Configuration | `nDCG@10` | `Recall@100` | Latency (`p50 / p95`) | Source Artifact |
|---|---|---|---|---|---|
| In-memory harness (`top_k=500`) | `bm25` (raw patient prose) | `0.2853` `[0.2074, 0.3659]` | `0.1173` | In-memory | [`trec_ct_2021_bm25.json`](../evaluation/results/trec_ct_2021_bm25.json) |
| In-memory harness (`top_k=500`) | `bm25_dedup_stop` (dedup + clinical stopwords) | `0.4077` `[0.3402, 0.4788]` | `0.1834` | In-memory | [`trec_ct_2021_hybrid_v2.json`](../evaluation/results/trec_ct_2021_hybrid_v2.json) |
| In-memory harness (`top_k=500`) | `dense_minilm` (`all-MiniLM-L6-v2`) | `0.3657` `[0.3069, 0.4224]` | `0.2162` | In-memory | [`trec_ct_2021_hybrid_v2.json`](../evaluation/results/trec_ct_2021_hybrid_v2.json) |
| In-memory harness (`top_k=500`) | `hybrid_rrf` (`bm25 + dense_minilm`) | `0.4303` `[0.3650, 0.5014]` | `0.2027` | In-memory | [`trec_ct_2021_hybrid_v2.json`](../evaluation/results/trec_ct_2021_hybrid_v2.json) |
| In-memory harness (`top_k=500`) | **`hybrid_rrf_dedup_stop`** | **`0.4768`** `[0.4187, 0.5433]` | **`0.2453`** | In-memory | [`trec_ct_2021_hybrid_v2.json`](../evaluation/results/trec_ct_2021_hybrid_v2.json) |
| Production PostgreSQL (`limit=100`) | `production_dense` (`pgvector` exact) | `0.3657` `[0.3069, 0.4224]` | `0.2162` | `965.06 ms / 1062.65 ms` | [`trec_ct_2021_production_pgvector.json`](../evaluation/results/trec_ct_2021_production_pgvector.json) |
| Production PostgreSQL (`limit=100`) | **`production_hybrid`** (`pgvector` + SQL BM25 RRF `k=60`) | **`0.4232`** `[0.3567, 0.4890]` | **`0.2447`** | `1740.28 ms / 2114.32 ms` | [`trec_ct_2021_production_pgvector.json`](../evaluation/results/trec_ct_2021_production_pgvector.json) |

- **Paired Test Significance (`n = 45`, `1,000`-resample bootstrap, `seed = 42`, uncorrected for multiple comparisons):**
  - `production_pgvector_hybrid` vs `production_pgvector_dense`: **`+0.0574` `nDCG@10`**, 95% CI **`[0.0113, 0.1026]`**, **`p = 0.021`** (excludes zero).
  - `production_pgvector_dense` matches in-memory `dense_minilm` identically (`0.3657`, `diff = 0.0000`).
  - Why production SQL hybrid (`0.4232`) trails in-memory `hybrid_rrf_dedup_stop` (`0.4768`): PostgreSQL's `trials.search_vector` indexes `title, condition, brief_summary, phase, status` without `eligibility_text` criteria rows; on `30` dev topics, omitting `eligibility_text` accounts for `-0.0817` `nDCG@10` (`0.4354 -> 0.3537`).

---

## 3. HNSW Indexing Scaling & Filtered Tenant Retrieval (`pgvector 0.8.5`)

Source: [`trec_ct_2021_hnsw_benchmark.json`](../evaluation/results/trec_ct_2021_hnsw_benchmark.json) (`375,580` trials, `m = 16`, `ef_construction = 64`, `733 MB` index built in `125.27 s`, `LIMIT 100`):

- **Unfiltered `375,580`-row vector scan latency (`p50 / p95`):**
  - Exact scan: **`134.04 ms / 164.08 ms`**
  - HNSW `ef_search = 100`: **`7.69 ms / 12.13 ms`** (**17.4x median speedup**; `Recall@10 vs exact = 0.9680`, `Recall@100 vs exact = 0.9080`, `min_returned_rows = 100`)
- **Production HNSW end-to-end (`MatchingService(limit=100)`, `n = 45`):** `hnsw_hybrid_ef100` achieves `nDCG@10 = 0.4218` (`p = 0.8961` vs exact `0.4232`) at `892.00 ms / 1177.34 ms` vs `1740.28 ms / 2114.32 ms`.
- **Multi-tenant filtered query fix:** With `hnsw.iterative_scan = off` and `ef_search = 40`, a `2%` hospital partition (`7,510` of `375,580` rows) returned **`0.97` rows on average** (`Recall@100 = 0.0097`). Setting [`HNSW_EF_SEARCH=100`](../services/ai-service/app/config/settings.py#L235-L240) and transaction-local [`HNSW_ITERATIVE_SCAN=relaxed_order`](../services/ai-service/app/config/settings.py#L242-L248) restored `100.0` mean rows and `0.9000` `Recall@100` (`0.9947` `Recall@10`) through `MatchingService` ([`trec_ct_2021_hnsw_filtered_service_verification.json`](../evaluation/results/trec_ct_2021_hnsw_filtered_service_verification.json)).

---

## 4. Stage-2 Eligibility Reasoning, Abstention & Continuous Ranking (`gemini-2.5-flash`)

- **Balanced `test` caches:** TREC 2021 (`n = 150`, `75/75`) achieved `0.9048` decided accuracy (`0.7730` macro-F1) at `72.0%` (`108/150`) intentional abstention (`Possibly Eligible`); SIGIR 2016 (`n = 150`, `50/50/50`) achieved `0.4667` 3-class accuracy (`0.4036` macro-F1) at `78.7%` abstention.
- **False-`Eligible` rate on gold `Not Eligible` trials:** `0/125` across `test` slices; **`1/170`** (`0.59%`, Wilson 95% CI `[0.0010, 0.0326]`) when including `trec_ct_2021 dev baseline`.
- **Confidence AUROC ranking ([`stage2_auroc_ranking.json`](../evaluation/results/stage2_auroc_ranking.json)):** Incorporating `confidence` as a within-tier ranking tie-breaker improves discrimination from `0.7173` -> **`0.9031`** (TREC 2021) and `0.7168` -> **`0.8534`** (SIGIR 2016). Confidence thresholds are **not** used to auto-promote `Possibly Eligible` verdicts in production because promoting at `T >= 0.60` caused `15`–`20` false-`Eligible` predictions on `Not Eligible` test cases (`RESULTS.md` Sec. 20).

---

## 5. Acquisition, Reproduction Commands & Limitations

- **Offline verification included in repo:**
  ```bash
  PYTHONPATH=services/ai-service pytest tests/evaluation/ -v
  python -m evaluation.benchmarks.check_loader --dataset tiny_fixture
  python -m evaluation.benchmarks.run_benchmark --dataset tiny_fixture --configs bm25 bm25_dedup_stop dense_minilm hybrid_rrf_dedup_stop --output /tmp/tiny_bench.json
  ```
- **Acquiring external collections (for full reproduction):** Obtain `trec_ct_2021`, `trec_ct_2022`, or `sigir_2016` from the NIST TREC CT / CSIRO DAP sources listed in [`evaluation/README.md`](../evaluation/README.md), place them under `evaluation/data/<dataset>/`, validate with `check_loader.py`, and run `run_benchmark.py`.
- **Limitations:** Reported `p`-values are uncorrected across multiple comparisons; `sigir_2016` top-10 candidates have low judgement density (`judged@10 = 0.06`–`0.18`); MedCPT Cross-Encoder (`0.5471` dev-selected `k=20`, ~`7.52s/query` CPU estimate) is harness-only; Stage-2 prompt calibration (`trec_ct_2021 dev variant` at `3/90` pairs) remains blocked by Gemini Free-Tier daily quota (`429`).
