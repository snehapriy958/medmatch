# MedMatch Benchmark Retrieval Evaluation Results

All numbers below are taken directly from committed JSON outputs in `evaluation/results/` using deterministic seed `42` (`dev_ratio = 0.4`, 1,000-resample bootstrap 95% CIs). No live LLM calls were executed in this suite.

---

## 1. Datasets & Evaluation Scope

| Dataset | Topics | Dev / Test Split | Trials | Qrels | Relevant Definition (`Recall@k`/`MRR`) | Graded `nDCG@10` |
|---|---|---|---|---|---|---|
| `trec_ct_2021` | 75 | 30 dev / 45 test | 375,580 | 35,832 (`0`: 27,232, `1`: 3,025, `2`: 5,575) | `grade >= 2` (Eligible) | TREC `2^rel - 1`, `log2(rank + 1)` |
| `trec_ct_2022` | 50 | 20 dev / 30 test | 375,580 (shared `collection21`) | 35,394 (`0`: 28,419, `1`: 3,036, `2`: 3,939) | `grade >= 2` (Eligible) | TREC `2^rel - 1`, `log2(rank + 1)` |
| `sigir_2016` | 60 (51 w/ qrels) | 24 dev (21 w/ rel>=1) / 36 test (30 w/ rel>=1) | 204,855 | 3,506 (`0`: 2,502, `1`: 625, `2`: 379) | `grade >= 1` (Possibly/Eligible) | TREC `2^rel - 1`, `log2(rank + 1)` |

> Note on `sigir_2016` `all_topics`: `qrels-clinical_trials.txt` includes 4 qrel-only topic IDs (`1158`, `2158`, `3158`, `4158`) not present in the 60-topic topics file (`51 + 4 = 55` evaluated queries in `all_topics`, vs exact `30` evaluated queries in the 36-topic held-out test split).

---

## 2. BM25 Variant Selection on `trec_ct_2021` (30 DEV Topics Only)

Source: [trec_ct_2021_bm25_dev_selection.json](./trec_ct_2021_bm25_dev_selection.json) (`top_k = 500`, `eval_split = dev`, `n = 30`).

| Config | nDCG@10 (95% CI) | P@10 (95% CI) | Recall@100 (95% CI) | Recall@500 (95% CI) | MRR (95% CI) |
|---|---|---|---|---|---|
| `bm25` | 0.3752 `[0.2806, 0.4691]` | 0.2133 `[0.1267, 0.3033]` | 0.1343 `[0.0895, 0.1830]` | 0.2581 `[0.1872, 0.3325]` | 0.4416 `[0.2963, 0.5873]` |
| `bm25_dedup` | 0.4200 `[0.3362, 0.5035]` | 0.2367 `[0.1500, 0.3267]` | 0.1732 `[0.1261, 0.2218]` | 0.3081 `[0.2473, 0.3787]` | **0.4462** `[0.3073, 0.5804]` |
| `bm25_dedup_stop` | **0.4354** `[0.3567, 0.5187]` | **0.2533** `[0.1667, 0.3467]` | **0.1802** `[0.1312, 0.2284]` | **0.3394** `[0.2714, 0.4122]` | 0.4283 `[0.3018, 0.5526]` |

**Dev Selection Decision:** **`bm25_dedup_stop`** (and corresponding **`hybrid_rrf_dedup_stop`**) led on dev `nDCG@10` (+0.0602 over `bm25`, +0.0154 over `bm25_dedup`), `P@10`, `Recall@100`, and `Recall@500`, and was frozen prior to test evaluation.

---

## 3. `trec_ct_2021` Retrieval & Hybrid RRF Results

Source: [trec_ct_2021_hybrid_v2.json](./trec_ct_2021_hybrid_v2.json) (`top_k = 500`).

### Held-Out Test Split (`n = 45` topics)

| Config | nDCG@10 (95% CI) | P@10 (95% CI) | Recall@100 (95% CI) | Recall@500 (95% CI) | MRR (95% CI) |
|---|---|---|---|---|---|
| `bm25` | 0.2853 `[0.2074, 0.3659]` | 0.1644 `[0.1022, 0.2311]` | 0.1173 `[0.0796, 0.1592]` | 0.2410 `[0.1811, 0.3061]` | 0.3309 `[0.2246, 0.4476]` |
| `bm25_dedup_stop` | 0.4077 `[0.3402, 0.4788]` | 0.2178 `[0.1622, 0.2800]` | 0.1834 `[0.1427, 0.2285]` | 0.3408 `[0.2851, 0.3981]` | 0.4328 `[0.3227, 0.5438]` |
| `dense_minilm` | 0.3657 `[0.3069, 0.4224]` | 0.2356 `[0.1822, 0.2911]` | 0.2162 `[0.1613, 0.2702]` | 0.4077 `[0.3326, 0.4750]` | 0.4815 `[0.3651, 0.5871]` |
| `hybrid_rrf` (old) | 0.4303 `[0.3650, 0.5014]` | 0.2711 `[0.2067, 0.3356]` | 0.2027 `[0.1557, 0.2505]` | 0.4243 `[0.3518, 0.4868]` | 0.4529 `[0.3491, 0.5629]` |
| `hybrid_rrf_dedup_stop` (new) | **0.4768** `[0.4187, 0.5433]` | **0.2867** `[0.2200, 0.3578]` | **0.2453** `[0.1943, 0.2980]` | **0.4601** `[0.3919, 0.5229]` | **0.4923** `[0.3779, 0.6015]` |

### All 75 Topics (`dev + test`, reported separately from test)

| Config | nDCG@10 (95% CI) | P@10 (95% CI) | Recall@100 (95% CI) | Recall@500 (95% CI) | MRR (95% CI) |
|---|---|---|---|---|---|
| `bm25` | 0.3213 `[0.2630, 0.3908]` | 0.1840 `[0.1373, 0.2413]` | 0.1241 `[0.0958, 0.1577]` | 0.2478 `[0.2013, 0.2987]` | 0.3752 `[0.2900, 0.4745]` |
| `bm25_dedup_stop` | 0.4188 `[0.3685, 0.4746]` | 0.2320 `[0.1813, 0.2853]` | 0.1821 `[0.1507, 0.2170]` | 0.3402 `[0.2969, 0.3869]` | 0.4310 `[0.3479, 0.5218]` |
| `dense_minilm` | 0.3600 `[0.3088, 0.4109]` | 0.2360 `[0.1933, 0.2827]` | 0.2168 `[0.1716, 0.2641]` | 0.4152 `[0.3612, 0.4721]` | 0.4754 `[0.3927, 0.5623]` |
| `hybrid_rrf` (old) | 0.4347 `[0.3882, 0.4935]` | 0.2707 `[0.2240, 0.3227]` | 0.2104 `[0.1703, 0.2546]` | 0.4230 `[0.3690, 0.4791]` | 0.4877 `[0.4110, 0.5770]` |
| `hybrid_rrf_dedup_stop` (new) | **0.4710** `[0.4240, 0.5223]` | **0.2787** `[0.2280, 0.3307]` | **0.2480** `[0.2064, 0.2917]` | **0.4569** `[0.4034, 0.5130]` | **0.5142** `[0.4299, 0.6012]` |

### Paired Bootstrap Comparisons (`nDCG@10` on 45 Test Topics)

| Comparison | Mean Diff (`A - B`) | 95% CI | `p`-value | Excludes Zero |
|---|---|---|---|---|
| `bm25_dedup_stop` vs `bm25` | +0.1224 | `[+0.0533, +0.1901]` | 0.002 | Yes |
| `hybrid_rrf_dedup_stop` vs `bm25_dedup_stop` | +0.0691 | `[+0.0126, +0.1212]` | 0.013 | Yes |
| `hybrid_rrf_dedup_stop` vs `dense_minilm` | +0.1111 | `[+0.0631, +0.1610]` | 0.001 | Yes |
| `hybrid_rrf_dedup_stop` vs `hybrid_rrf` | +0.0465 | `[+0.0046, +0.0918]` | 0.038 | Yes |

*(Note: JSON stores `config_a - config_b` with `bm25` or `dense_minilm` as `config_a`, so signs above reflect improved minus baseline.)*

---

## 4. Uncapped Cosine Distance Threshold Sweep (`dense_minilm`, `trec_ct_2021`)

Source: `dev_threshold_sweep` in [trec_ct_2021_hybrid_v2.json](./trec_ct_2021_hybrid_v2.json) (`top_k_pool = 500`, dense retrieval only, `cosine_distance = 1 - cosine_similarity`).

### 30 DEV Topics (`0.30..0.90` step `0.05`)

| Threshold | Uncapped Avg Kept | Uncapped Mean Elig. | Uncapped Prec. | Uncapped Recall | Uncapped F1 | `<=20` Budget Avg Kept | `<=20` Budget Mean Elig. | `<=20` Budget Recall | `<=20` Budget Prec. |
|---|---|---|---|---|---|---|---|---|---|
| 0.30 | 2.83 | 0.67 | 0.0758 | 0.0145 | 0.0243 | 2.77 | 0.60 | 0.0139 | 0.0741 |
| 0.35 | 25.20 | 2.57 | 0.2032 | 0.0446 | 0.0732 | 7.80 | 1.53 | 0.0324 | 0.2116 |
| 0.40 | 106.17 | 9.33 | **0.2151** | 0.1286 | 0.1610 | 14.20 | 2.97 | 0.0566 | **0.2319** |
| **0.45** *(uncapped F1 best)* | 205.90 | 18.37 | 0.1636 | 0.2329 | **0.1922** | 18.50 | 3.70 | 0.0745 | 0.2171 |
| 0.50 | 346.27 | 27.50 | 0.1127 | 0.3554 | 0.1711 | 19.73 | 4.00 | 0.0887 | 0.2100 |
| **0.55** *(<=20 budget rec.)* | 459.40 | 29.93 | 0.0829 | 0.4034 | 0.1376 | 20.00 | **4.10** | **0.0930** | 0.2050 |
| 0.60 | 484.20 | 30.70 | 0.0667 | 0.4265 | 0.1154 | 20.00 | 4.10 | 0.0930 | 0.2050 |
| 0.65..0.90 | 500.00 *(pool cap)* | 30.70 | 0.0614 | 0.4265 | 0.1073 | 20.00 | 4.10 | 0.0930 | 0.2050 |

- **Held-out 45 TEST Topic Confirmation** at `(threshold = 0.55, max_candidates_cap = 20)`: `avg_candidates_kept = 20.0`, `mean_eligible_retrieved = 3.98`, `precision = 0.1989`, `recall = 0.0893`, `f1 = 0.1233`.

---

## 5. Generalization on `trec_ct_2022`

Source: [trec_ct_2022_retrieval.json](./trec_ct_2022_retrieval.json) (`top_k = 500`, reusing identical `collection21` MiniLM embeddings `d0d55920766a3898`).

### Held-Out Test Split (`n = 30` topics)

| Config | nDCG@10 (95% CI) | P@10 (95% CI) | Recall@100 (95% CI) | Recall@500 (95% CI) | MRR (95% CI) |
|---|---|---|---|---|---|
| `bm25` | 0.3472 `[0.2491, 0.4473]` | 0.2233 `[0.1400, 0.3100]` | 0.1585 `[0.1104, 0.2081]` | 0.2917 `[0.2183, 0.3604]` | 0.4514 `[0.3087, 0.5944]` |
| `bm25_dedup_stop` | 0.4648 `[0.3836, 0.5481]` | 0.3067 `[0.2300, 0.3900]` | 0.2026 `[0.1608, 0.2482]` | 0.3754 `[0.3132, 0.4409]` | 0.4736 `[0.3360, 0.6088]` |
| `dense_minilm` | 0.4356 `[0.3336, 0.5364]` | 0.3300 `[0.2367, 0.4267]` | 0.2207 `[0.1644, 0.2809]` | 0.4345 `[0.3442, 0.5272]` | 0.5257 `[0.3913, 0.6646]` |
| `hybrid_rrf_dedup_stop` | **0.5243** `[0.4243, 0.6237]` | **0.3700** `[0.2733, 0.4667]` | **0.2806** `[0.2202, 0.3429]` | **0.4989** `[0.4131, 0.5856]` | **0.5772** `[0.4406, 0.7168]` |

### All 50 Topics

| Config | nDCG@10 (95% CI) | P@10 (95% CI) | Recall@100 (95% CI) | Recall@500 (95% CI) | MRR (95% CI) |
|---|---|---|---|---|---|
| `bm25` | 0.3079 `[0.2332, 0.3854]` | 0.2100 `[0.1480, 0.2740]` | 0.1647 `[0.1213, 0.2082]` | 0.3024 `[0.2454, 0.3615]` | 0.4444 `[0.3295, 0.5599]` |
| `bm25_dedup_stop` | 0.4452 `[0.3716, 0.5181]` | 0.3120 `[0.2460, 0.3800]` | 0.2167 `[0.1741, 0.2587]` | 0.3970 `[0.3406, 0.4528]` | 0.5285 `[0.4145, 0.6400]` |
| `dense_minilm` | 0.3966 `[0.3179, 0.4673]` | 0.3060 `[0.2320, 0.3740]` | 0.2383 `[0.1925, 0.2898]` | 0.4600 `[0.3925, 0.5329]` | 0.5040 `[0.4005, 0.6147]` |
| `hybrid_rrf_dedup_stop` | **0.4896** `[0.4086, 0.5642]` | **0.3520** `[0.2760, 0.4260]` | **0.2927** `[0.2427, 0.3426]` | **0.5255** `[0.4587, 0.5884]` | **0.5702** `[0.4515, 0.6734]` |

- Test Paired Comparisons (`n = 30`): `bm25_dedup_stop` vs `bm25` `+0.1176` (`95% CI [+0.0478, +0.1978]`, `p = 0.003`, excludes zero); `hybrid_rrf_dedup_stop` vs `bm25` `+0.1770` (`95% CI [+0.0650, +0.2829]`, `p = 0.004`, excludes zero); `hybrid_rrf_dedup_stop` vs `dense_minilm` `+0.0886` (`95% CI [+0.0293, +0.1540]`, `p = 0.008`, excludes zero).

---

## 6. MedCPT Top-100 Candidate Reranker (`trec_ct_2021`)

Source: [trec_ct_2021_medcpt_rerank.json](./trec_ct_2021_medcpt_rerank.json) (`ncbi/MedCPT-Query-Encoder` + `ncbi/MedCPT-Article-Encoder`, CLS pooling, `max_length = 512`, `6,282` unique top-100 Stage-1 docs across all 75 topics).

| Config | Split | nDCG@10 (95% CI) | P@10 (95% CI) | Recall@100 (95% CI) | MRR (95% CI) |
|---|---|---|---|---|---|
| `hybrid_rrf_dedup_stop` | `test` (`n = 45`) | **0.4768** `[0.4187, 0.5433]` | **0.2867** `[0.2200, 0.3578]` | 0.2453 `[0.1943, 0.2980]` | **0.4923** `[0.3779, 0.6015]` |
| `hybrid_rrf_dedup_stop_medcpt_rerank100` | `test` (`n = 45`) | 0.3220 `[0.2767, 0.3670]` | 0.1733 `[0.1289, 0.2244]` | 0.2453 `[0.1943, 0.2980]` | 0.4059 `[0.2990, 0.5248]` |
| `hybrid_rrf_dedup_stop_medcpt_rerank100` | `all_topics` (`n = 75`) | 0.3292 `[0.2895, 0.3707]` | 0.1840 `[0.1480, 0.2240]` | 0.2480 `[0.2064, 0.2917]` | 0.3980 `[0.3159, 0.4836]` |

- **Paired Bootstrap (`hybrid_rrf_dedup_stop` minus `medcpt_rerank100`, 45 test topics):** `+0.1548` `nDCG@10` (`95% CI [+0.0960, +0.2135]`, `p = 0.001`, excludes zero). Zero-shot bi-encoder MedCPT reranking on `full_text()` (`max_length = 512`) significantly degraded top-10 ranking relative to Stage-1 `hybrid_rrf_dedup_stop`.

---

## 7. Cross-Dataset Evaluation on `sigir_2016`

Source: [sigir_2016_retrieval.json](./sigir_2016_retrieval.json) (`204,855` trials, `min_relevance = 1`, MiniLM fingerprint `554401212870a46c`).

### Held-Out Test Split (`n = 36` test topics, `30` evaluated queries with `>= 1` grade>=1 doc)

| Config | nDCG@10 (95% CI) | P@10 (95% CI) | Recall@100 (95% CI) | Recall@500 (95% CI) | MRR (95% CI) |
|---|---|---|---|---|---|
| `bm25` | 0.0334 `[0.0116, 0.0593]` | 0.0367 `[0.0133, 0.0600]` | 0.1182 `[0.0631, 0.1835]` | 0.2023 `[0.1241, 0.2882]` | 0.0959 `[0.0368, 0.1742]` |
| `bm25_dedup_stop` | **0.0614** `[0.0284, 0.1010]` | **0.0667** `[0.0333, 0.1100]` | 0.1444 `[0.0867, 0.2112]` | 0.2290 `[0.1457, 0.3259]` | 0.1622 `[0.0766, 0.2579]` |
| `dense_minilm` | 0.0243 `[0.0054, 0.0463]` | 0.0200 `[0.0067, 0.0333]` | 0.0818 `[0.0380, 0.1325]` | 0.2138 `[0.1340, 0.3074]` | 0.1058 `[0.0250, 0.2068]` |
| `hybrid_rrf_dedup_stop` | 0.0501 `[0.0206, 0.0843]` | 0.0433 `[0.0200, 0.0700]` | **0.1462** `[0.0912, 0.2067]` | **0.2900** `[0.1982, 0.3966]` | **0.1672** `[0.0715, 0.2819]` |

- **Test Paired Comparisons (`n = 30` evaluated queries):** `bm25_dedup_stop` vs `dense_minilm` `+0.0371` (`95% CI [+0.0038, +0.0726]`, `p = 0.035`); `hybrid_rrf_dedup_stop` vs `dense_minilm` `+0.0258` (`95% CI [+0.0036, +0.0546]`, `p = 0.042`). On sparse SIGIR qrels, `bm25_dedup_stop` leads `nDCG@10` while `hybrid_rrf_dedup_stop` leads `Recall@100`, `Recall@500`, and `MRR`.
- **All-Topics Row (`n = 60` topics; `55` evaluated queries including 4 qrel-only topic IDs):** `hybrid_rrf_dedup_stop` achieves `nDCG@10 = 0.0423 [0.0225, 0.0623]`, `P@10 = 0.0400 [0.0236, 0.0564]`, `Recall@100 = 0.1656 [0.1121, 0.2245]`, `Recall@500 = 0.3003 [0.2269, 0.3763]`, `MRR = 0.1425 [0.0777, 0.2089]`.

---

## 8. Stage-2 LLM Evaluation Readiness & Command Plan (No Live Calls Run)

- `GOOGLE_API_KEY`: `no` in process environment, `yes` in repository `.env`, `no` in `services/ai-service/.env` (never printed).
- Local Ollama (`http://localhost:11434/api/tags` and `ollama` CLI): not reachable / not installed locally.
- Exact Commands (`per_topic` end-to-end + `--stage2-isolated-size 150` balanced pairs):
  - **SIGIR 2016** (150 balanced pairs: 50 `Eligible`, 50 `Not Eligible`, 50 `Possibly Eligible`; total `<= 170` calls with `--max-topics 20`):
    ```powershell
    $env:PYTHONPATH=".;services/ai-service"; services/ai-service\.venv\Scripts\python.exe evaluation/benchmarks/run_benchmark.py --dataset sigir_2016 --data-dir evaluation/data/sigir_2016 --configs hybrid_rrf_dedup_stop --with-llm --llm-provider gemini --max-topics 20 --llm-trials-per-topic 5 --llm-batch-mode per_topic --stage2-isolated-size 150 --checkpoint evaluation/.cache/sigir_2016/llm_checkpoint.jsonl --output evaluation/results/sigir_2016_llm.json
    ```
  - **TREC CT 2021** (150 balanced pairs: 75 `Eligible`, 75 `Not Eligible`; `20` end-to-end + `150` isolated = `170` calls with `--max-topics 20`, or `195` calls with `--max-topics 0`):
    ```powershell
    $env:PYTHONPATH=".;services/ai-service"; services/ai-service\.venv\Scripts\python.exe evaluation/benchmarks/run_benchmark.py --dataset trec_ct_2021 --data-dir evaluation/data/trec_ct_2021 --configs hybrid_rrf_dedup_stop --with-llm --llm-provider gemini --max-topics 20 --llm-trials-per-topic 5 --llm-batch-mode per_topic --stage2-isolated-size 150 --checkpoint evaluation/.cache/trec_ct_2021/llm_checkpoint.jsonl --output evaluation/results/trec_ct_2021_llm.json
    ```
