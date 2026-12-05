# MedMatch Benchmark Evaluation Results

All numbers below are taken directly from committed JSON outputs in `evaluation/results/` using deterministic seed `42` (`dev_ratio = 0.4`, 1,000-resample bootstrap 95% CIs). Note: reported paired bootstrap *p*-values are **uncorrected for multiple comparisons**.

---

## 1. Datasets & Evaluation Scope

| Dataset | Topics | Dev / Test Split | Trials | Qrels | Relevant Definition (`Recall@k`/`MRR`) | Graded `nDCG@10` |
|---|---|---|---|---|---|---|
| `trec_ct_2021` | 75 | 30 dev / 45 test | 375,580 | 35,832 (`0`: 27,232, `1`: 3,025, `2`: 5,575) | `grade >= 2` (Eligible) | TREC `2^rel - 1`, `log2(rank + 1)` |
| `trec_ct_2022` | 50 | 20 dev / 30 test | 375,580 (shared `collection21`) | 35,394 (`0`: 28,419, `1`: 3,036, `2`: 3,939) | `grade >= 2` (Eligible) | TREC `2^rel - 1`, `log2(rank + 1)` |
| `sigir_2016` | 60 (51 w/ qrels) | 24 dev (21 w/ rel>=1) / 36 test (30 w/ rel>=1) | 204,855 | 3,506 (`0`: 2,502, `1`: 625, `2`: 379) | `grade >= 1` (Possibly/Eligible) | TREC `2^rel - 1`, `log2(rank + 1)` |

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

### Paired Bootstrap Comparisons (`nDCG@10` on 45 Test Topics, Uncorrected for Multiple Comparisons)

| Comparison | Mean Diff | 95% CI | `p`-value (uncorrected) | Excludes Zero |
|---|---|---|---|---|
| `bm25_dedup_stop` vs `bm25` | +0.1224 | `[+0.0533, +0.1901]` | 0.002 | Yes |
| `hybrid_rrf_dedup_stop` vs `bm25_dedup_stop` | +0.0691 | `[+0.0126, +0.1212]` | 0.013 | Yes |
| `hybrid_rrf_dedup_stop` vs `dense_minilm` | +0.1111 | `[+0.0631, +0.1610]` | 0.001 | Yes |
| `hybrid_rrf_dedup_stop` vs `hybrid_rrf` | +0.0465 | `[+0.0046, +0.0918]` | 0.038 | Yes |

### Leakage Check Excluding Diagnostic Topics `{3, 8, 10}` (`n = 42` Test Topics)

All three diagnostic failure-analysis topics (`3`, `8`, and `10`) reside in the held-out `test` split (none in `dev`). Excluding them leaves `42` untouched test topics:

| Config (`test`, `n = 42`) | nDCG@10 (95% CI) | P@10 (95% CI) | Recall@100 (95% CI) | Recall@500 (95% CI) | MRR (95% CI) |
|---|---|---|---|---|---|
| `bm25` | 0.3057 `[0.2235, 0.3921]` | 0.1762 `[0.1167, 0.2500]` | 0.1257 `[0.0859, 0.1691]` | 0.2579 `[0.1991, 0.3286]` | 0.3545 `[0.2411, 0.4693]` |
| `bm25_dedup_stop` | 0.4216 `[0.3458, 0.4991]` | 0.2286 `[0.1690, 0.2976]` | 0.1882 `[0.1470, 0.2403]` | 0.3419 `[0.2799, 0.4044]` | 0.4504 `[0.3278, 0.5641]` |
| `dense_minilm` | 0.3674 `[0.3065, 0.4288]` | 0.2333 `[0.1810, 0.2857]` | 0.2141 `[0.1580, 0.2795]` | 0.4084 `[0.3313, 0.4890]` | 0.4683 `[0.3560, 0.5898]` |
| `hybrid_rrf` | 0.4454 `[0.3830, 0.5146]` | 0.2786 `[0.2190, 0.3452]` | 0.2060 `[0.1584, 0.2572]` | 0.4284 `[0.3540, 0.5044]` | 0.4487 `[0.3448, 0.5604]` |
| `hybrid_rrf_dedup_stop` | **0.4902** `[0.4240, 0.5565]` | **0.2976** `[0.2310, 0.3690]` | **0.2445** `[0.1933, 0.3048]` | **0.4583** `[0.3897, 0.5345]` | **0.5106** `[0.3994, 0.6312]` |

---

## 4. Candidate Budget & Uncapped Threshold Sweep (`trec_ct_2021`)

### Downstream Candidate Budget Analysis (`hybrid_rrf_dedup_stop`, 45 Test Topics)

| Cutoff `k` | `P@k` (95% CI) | Mean Eligible Found (95% CI) | Hit Rate (`>= 1` eligible in top-`k`) (95% CI) |
|---|---|---|---|
| 10 | 0.2867 `[0.2200, 0.3578]` | 2.87 `[2.20, 3.58]` | 0.8000 `[0.6667, 0.9111]` |
| 20 | 0.2533 `[0.2000, 0.3067]` | 5.07 `[4.00, 6.13]` | 0.9111 `[0.8222, 0.9778]` |
| 30 | 0.2222 `[0.1763, 0.2704]` | 6.67 `[5.29, 8.11]` | 0.9333 `[0.8667, 1.0000]` |
| 50 | 0.1862 `[0.1476, 0.2271]` | 9.31 `[7.38, 11.36]` | 0.9333 `[0.8667, 1.0000]` |

### Production Pre-LLM Retrieval Settings (Code Inspection)

- **`TOP_K_RESULTS` default:** `5` (`ge=1, le=100`) in [settings.py](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/config/settings.py#L187-L191); wired as default `MatchingRequest.limit` in [matching.py](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/api/routes/matching.py#L39-L45) and forwarded to `/evaluate` at [matching.py](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/api/routes/matching.py#L131-L137). Service method `evaluate_eligibility` signature default is `limit: int = 10` at [matching_service.py](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/services/matching_service.py#L634).
- **`SIMILARITY_THRESHOLD` default:** `0.75` (`ge=0.0, le=2.0`, max cosine distance accepted) in [settings.py](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/config/settings.py#L193-L201), enforced at [matching_service.py](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/services/matching_service.py#L304-L309).
- **Maximum candidates sent to Gemini:** Hard ceiling `100` trials via `limit = max(1, min(limit, 100))` in [matching_service.py](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/services/matching_service.py#L260) and [matching_service.py](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/services/matching_service.py#L648-L651); default API requests send up to `5` retrieved trials (with full criteria per trial) into [matching_service.py](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/services/matching_service.py#L773-L777).

### Uncapped Cosine Distance Threshold Sweep (`dense_minilm`, 30 DEV Topics, `top_k_pool = 500`)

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

- **Held-out 45 TEST Confirmation** at `(threshold = 0.55, max_candidates_cap = 20)`: `avg_candidates_kept = 20.0`, `mean_eligible_retrieved = 3.98`, `precision = 0.1989`, `recall = 0.0893`, `f1 = 0.1233`.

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

- Test Paired Comparisons (`n = 30`, uncorrected): `bm25_dedup_stop` vs `bm25` `+0.1176` (`[+0.0478, +0.1978]`, `p = 0.003`); `hybrid_rrf_dedup_stop` vs `bm25` `+0.1770` (`[+0.0650, +0.2829]`, `p = 0.004`); `hybrid_rrf_dedup_stop` vs `dense_minilm` `+0.0886` (`[+0.0293, +0.1540]`, `p = 0.008`).

---

## 6. MedCPT Model Card Audit, Bi-Encoder & Cross-Encoder Reranking (`trec_ct_2021`)

- **Official model-card `max_length` settings:**
  - `ncbi/MedCPT-Query-Encoder` (<https://huggingface.co/ncbi/MedCPT-Query-Encoder>): **`max_length=64`**. (Initial run had a mismatch at `max_length=512`; fixed in `make_medcpt_encoders(..., query_max_length=64, article_max_length=512)` while reusing all `6,282` cached article vectors.)
  - `ncbi/MedCPT-Article-Encoder` (<https://huggingface.co/ncbi/MedCPT-Article-Encoder>): **`max_length=512`**.
  - `ncbi/MedCPT-Cross-Encoder` (<https://huggingface.co/ncbi/MedCPT-Cross-Encoder>): **`max_length=512`** on `(query, article)` pairs, scored via `AutoModelForSequenceClassification` logits.

| Config (`trec_ct_2021` top-100 rerank) | Split | nDCG@10 (95% CI) | P@10 (95% CI) | Recall@100 | MRR | Paired Diff vs Stage-1 (Test 45, uncorrected `p`) |
|---|---|---|---|---|---|---|
| `hybrid_rrf_dedup_stop` (Stage-1) | `test` (`45`) | 0.4768 `[0.4187, 0.5433]` | 0.2867 `[0.2200, 0.3578]` | 0.2453 | 0.4923 | — |
| Bi-encoder (`query_max=512`) | `test` (`45`) | 0.3220 `[0.2767, 0.3670]` | 0.1733 `[0.1289, 0.2244]` | 0.2453 | 0.4059 | `-0.1548` `[-0.2135, -0.0960]`, `p = 0.001` |
| Bi-encoder (`query_max=64`) | `test` (`45`) | 0.3363 `[0.2896, 0.3858]` | 0.1844 `[0.1378, 0.2356]` | 0.2453 | 0.4272 | `-0.1405` `[-0.2086, -0.0760]`, `p = 0.001` |
| **Cross-Encoder (`max_length=512`)** | `test` (`45`) | **0.5238** `[0.4688, 0.5833]` | **0.3444** `[0.2733, 0.4111]` | 0.2453 | **0.5277** | **+0.0470** `[+0.0069, +0.0844]`, `p = 0.019` |
| Cross-Encoder (`max_length=512`) | `all_topics` (`75`) | 0.5003 `[0.4519, 0.5488]` | 0.3387 `[0.2827, 0.3947]` | 0.2480 | 0.5050 | — |

Sources: [trec_ct_2021_medcpt_rerank.json](./trec_ct_2021_medcpt_rerank.json), [trec_ct_2021_medcpt_rerank_q64.json](./trec_ct_2021_medcpt_rerank_q64.json), [trec_ct_2021_medcpt_cross_rerank.json](./trec_ct_2021_medcpt_cross_rerank.json) (`7,500` Cross-Encoder pairs in `2,817.03s`, `2.66 pairs/s`).

---

## 7. `sigir_2016` Topic-ID Audit, Cross-Dataset Retrieval, and `judged@10`

### Topic-ID Audit

- **Topics file (`topics-2014_2015-description.topics`):** `60` `<NUM>` IDs formatted as `<year><num>` (`20141`–`201430` and `20151`–`201530`).
- **Qrels file (`qrels-clinical_trials.txt`, CSIRO DAP `csiro:17152` v1):** `55` unique col-0 IDs = `51` exact matches to `2014*`/`2015*` + `4` qrel-only IDs (`1158`, `2158`, `3158`, `4158`), leaving `9` topics unjudged (`201419`, `201420`, `201425`, `201428`, `201514`, `201515`, `201519`, `201522`, `201526`). Inspection of the trials judged by `1158`–`4158` shows they rate the same pediatric sleep-apnea trials as topic `20158` (`"10 yo boy with nighttime snoring..."`).
- **Verdict — NO loader ID-mapping bug:** Cross-checking CSIRO DAP v4 (`22333`, `2016-05-25`) confirmed `0` diffs across all `51` shared topic IDs; CSIRO itself removed the stray `1158..4158` IDs and supplied qrels for `8` of those `9` topics in v4 (`59/60` judged, leaving only `201428`).

### `sigir_2016` Held-Out Test Split (`n = 36` topics, `30` evaluated queries)

Source: [sigir_2016_retrieval.json](./sigir_2016_retrieval.json) (`204,855` trials, `min_relevance = 1`, MiniLM fingerprint `554401212870a46c`).

| Config | nDCG@10 (95% CI) | P@10 (95% CI) | Recall@100 (95% CI) | Recall@500 (95% CI) | MRR (95% CI) |
|---|---|---|---|---|---|
| `bm25` | 0.0334 `[0.0116, 0.0593]` | 0.0367 `[0.0133, 0.0600]` | 0.1182 `[0.0631, 0.1835]` | 0.2023 `[0.1241, 0.2882]` | 0.0959 `[0.0368, 0.1742]` |
| `bm25_dedup_stop` | **0.0614** `[0.0284, 0.1010]` | **0.0667** `[0.0333, 0.1100]` | 0.1444 `[0.0867, 0.2112]` | 0.2290 `[0.1457, 0.3259]` | 0.1622 `[0.0766, 0.2579]` |
| `dense_minilm` | 0.0243 `[0.0054, 0.0463]` | 0.0200 `[0.0067, 0.0333]` | 0.0818 `[0.0380, 0.1325]` | 0.2138 `[0.1340, 0.3074]` | 0.1058 `[0.0250, 0.2068]` |
| `hybrid_rrf_dedup_stop` | 0.0501 `[0.0206, 0.0843]` | 0.0433 `[0.0200, 0.0700]` | **0.1462** `[0.0912, 0.2067]` | **0.2900** `[0.1982, 0.3966]` | **0.1672** `[0.0715, 0.2819]` |

### `judged@10` Across Datasets & Configs (Fraction of Top-10 With Any Qrel)

Source: [judged_at_10_summary.json](./judged_at_10_summary.json) (held-out `test` split / `all_topics`).

| Config | `sigir_2016` Test (`30` w/ qrels) | `trec_ct_2021` Test (`45`) | `trec_ct_2022` Test (`30`) |
|---|---|---|---|
| `bm25` | 0.1000 `[0.0633, 0.1400]` | 0.6956 `[0.6178, 0.7667]` | 0.7233 `[0.6167, 0.8267]` |
| `bm25_dedup_stop` | **0.1800** `[0.1300, 0.2367]` | **0.8556** `[0.8156, 0.8956]` | 0.9200 `[0.8800, 0.9600]` |
| `dense_minilm` | 0.0633 `[0.0333, 0.0967]` | 0.5467 `[0.4733, 0.6200]` | 0.7433 `[0.6567, 0.8200]` |
| `hybrid_rrf` | — | 0.7644 `[0.7022, 0.8222]` | — |
| `hybrid_rrf_dedup_stop` | 0.1367 `[0.1000, 0.1767]` | 0.8133 `[0.7622, 0.8578]` | **0.9233** `[0.8767, 0.9667]` |
| `medcpt_bi_rerank100` | — | 0.6267 `[0.5844, 0.6689]` | — |
| `medcpt_cross_rerank100` | — | 0.7978 `[0.7400, 0.8511]` | — |

On `sigir_2016`, `82%–94%` of top-10 retrieved trials are unjudged (`judged@10 = 0.0633–0.1800`), whereas `trec_ct_2021` and `trec_ct_2022` have `81%–92%` judged density at top-10 under `bm25_dedup_stop` / `hybrid_rrf_dedup_stop`.

---

## 8. Stage-2 Isolated LLM Evaluation (`gemini:gemini-2.5-flash`)

All runs below used `gemini:gemini-2.5-flash`, `temperature = 0.0`, `--llm-rpm 10`, `--stage2-isolated-only` (no end-to-end calls), and the production schema/validator fail-safe (`errors = 0`).

| Run | Mode / Gold Class Balance | Accuracy (95% CI) | Macro-F1 (95% CI) | Abstention Rate (`Possibly Eligible`) | Per-Class Precision / Recall (Support) | Tokens (`in / out / total`) | Calls (`live / ckpt / retries / err`) |
|---|---|---|---|---|---|---|---|
| SIGIR Pilot (`n = 30`) | 3-class (`10/10/10`) | 0.4333 `[0.2667, 0.6000]` | 0.3889 `[0.2055, 0.5558]` | 0.7667 (`23/30`) | `Elig` 1.000/0.100 (`10`), `Poss` 0.348/0.800 (`10`), `NotElig` 0.667/0.400 (`10`) | 142,173 / 11,377 / 153,550 | `30 / 0 / 12 / 0` |
| **SIGIR Full (`n = 150`)** | 3-class (`50/50/50`) | 0.4667 `[0.3867, 0.5467]` | 0.4036 `[0.3366, 0.4726]` | 0.7867 (`118/150`) | `Elig` 0.750/0.060 (`50`), `Poss` 0.381/0.900 (`50`), `NotElig` 0.786/0.440 (`50`) | 568,005 / 46,247 / 614,252 | `120 / 30 / 40 / 0` |
| **TREC 2021 (`n = 150`)** | Binary (`75 Elig / 75 Not Elig`) + abstention | Decided: **0.9048** `[0.8095, 0.9762]` (Exact: `0.2533`) | Decided: **0.7730** `[0.4684, 0.9477]` | 0.7200 (`108/150`: `68` Elig, `40` Not Elig) | Decided (`n=42`): `Elig` **1.000**/0.4286 (`7`), `NotElig` 0.8974/**1.0000** (`35`) | 768,593 / 60,165 / 828,758 | `150 / 0 / 57 / 0` |

- **TREC CT 2021 Excluded Class (`grade == 1`) Breakdown (`excluded_grade1_breakdown`):** Among `8` sampled grade-1 excluded trials, **`recall_as_not_eligible = 0.2500`** (`2` predicted `Not Eligible`, `6` predicted `Possibly Eligible`, and `0` predicted `Eligible`). Across all `75` gold `Not Eligible` pairs in TREC 2021 (`confusion_matrix`: `[[3, 68, 4], [0, 40, 35]]`) and all `50` in SIGIR 2016 (`confusion_matrix`: `[[3, 45, 2], [1, 45, 4], [0, 28, 22]]`), Gemini 2.5 Flash produced `0 / 125` false-positive `Eligible` verdicts on `Not Eligible` trials on those `test` slices. *(Superseded by Section 15: adding the `45` gold `Not Eligible` pairs from `trec_ct_2021 dev baseline` brings the combined baseline false-`Eligible` count to **`1 / 170`** = `0.59%`, Wilson 95% CI `[0.0010, 0.0326]`; topic `27` / `NCT04269330`, gold relevance `0`.)*

Sources: [sigir_2016_stage2_30.json](./sigir_2016_stage2_30.json), [sigir_2016_stage2_150.json](./sigir_2016_stage2_150.json), [trec_ct_2021_stage2_150.json](./trec_ct_2021_stage2_150.json).

---

## 9. Stage-2 Abstention & Retry Diagnosis (Cache-Only Audit)

Audit over cached responses in [sigir_2016_stage2_150.json](./sigir_2016_stage2_150.json) (`n = 150`, `0` missing) and [trec_ct_2021_stage2_150.json](./trec_ct_2021_stage2_150.json) (`n = 150`, `0` missing) classifies `Possibly Eligible` outputs by origin (95% Wilson CIs):

| Dataset | Total Abstained | (a) Model-Declared | (b) Validator Fallback | (c) Error / Retry Exhaustion | Abstained by Gold Class |
|---|---|---|---|---|---|
| `sigir_2016` (`n=150`) | `118/150` = `0.7867` `[0.7144, 0.8446]` | `117/150` = `0.7800` `[0.7072, 0.8388]` | `1/150` = `0.0067` `[0.0012, 0.0368]` *(topic `20147`, `NCT00296790`, duplicate ID)* | `0/150` = `0.0000` `[0.0000, 0.0250]` | `Eligible` `45/50` (`0.9000`); `Not Eligible` `28/50` (`0.5600`, incl. `1` fallback); `Possibly Eligible` `45/50` (`0.9000`) |
| `trec_ct_2021` (`n=150`) | `108/150` = `0.7200` `[0.6433, 0.7857]` | `108/150` = `0.7200` `[0.6433, 0.7857]` | `0/150` = `0.0000` `[0.0000, 0.0250]` | `0/150` = `0.0000` `[0.0000, 0.0250]` | `Eligible` `68/75` (`0.9067`); `Not Eligible` `40/75` (`0.5333`) |

- **Prompt Cause:** In [trial_matching_prompt.py](file:///c:/Developers/Sneha/Projects/MEDMATCH_V2/services/ai-service/app/prompts/trial_matching_prompt.py#L735-L750), the `Possibly Eligible` rules require returning `Possibly Eligible` whenever *"One or more eligibility requirements remain unknown"* and forbid returning `Eligible` *"while any critical eligibility requirement remains unknown"*. Because TREC/SIGIR vignettes are brief case histories omitting routine trial lab/performance labs, `90.0%–90.7%` of true `Eligible` pairs abstain cleanly by prompt design rather than schema failure.
- **Retry Attribution (`40` SIGIR, `57` TREC):** `BaseLLMProvider._is_retryable` retries HTTP `429` / `rate limit` / `resource_exhausted`, `502` / `503` / `504`, `timeout` / `temporarily`, and `httpx.TimeoutException` / `TransportError`, **not** `json.loads` failures (`invalid JSON retries = 0`). Per-retry exception causes are incremented in aggregate `stats.retries` without per-cause logging, so the exact split among `429`/`503`/timeouts is not recoverable from cached logs without live instrumentation.

---

## 10. `sigir_2016` CSIRO DAP v4 (`22333`) Cross-Check & Retrieval

Source: [sigir_2016_v4_retrieval.json](./sigir_2016_v4_retrieval.json) & [sigir_2016_v4_judged_at_10.json](./sigir_2016_v4_judged_at_10.json) (`60` topics, `204,855` trials, `3,870` qrels across `59/60` topics, `3,626` judged trials, `0` missing corpus trials; grades `{0: 2764, 1: 685, 2: 421}`; MiniLM fingerprint `554401212870a46c` unchanged).

| Config (`sigir_2016`, Held-Out Test) | Qrels Version | Test `nDCG@10` (95% CI) | Test `Recall@100` (95% CI) | Test `judged@10` | All `nDCG@10` (`n=51` v1 / `n=59` v4) |
|---|---|---|---|---|---|
| `bm25_dedup_stop` | v1 (`3,506` qrels) | **0.0614** `[0.0284, 0.1010]` | 0.1444 `[0.0867, 0.2112]` | 0.1800 `[0.1300, 0.2367]` | — |
| `bm25_dedup_stop` | **v4 (`3,870` qrels)** | **0.0591** `[0.0275, 0.0942]` | 0.1345 `[0.0851, 0.1911]` | 0.1778 `[0.1361, 0.2222]` | **0.0500** `[0.0275, 0.0728]` |
| `dense_minilm` | v1 (`3,506` qrels) | 0.0243 `[0.0054, 0.0463]` | 0.0818 `[0.0380, 0.1325]` | 0.0633 `[0.0333, 0.0967]` | — |
| `dense_minilm` | **v4 (`3,870` qrels)** | 0.0225 `[0.0062, 0.0418]` | 0.0971 `[0.0563, 0.1444]` | 0.0639 `[0.0361, 0.0917]` | 0.0284 `[0.0134, 0.0458]` |
| `hybrid_rrf_dedup_stop` | v1 (`3,506` qrels) | 0.0501 `[0.0206, 0.0843]` | **0.1462** `[0.0912, 0.2067]` | 0.1367 `[0.1000, 0.1767]` | — |
| `hybrid_rrf_dedup_stop` | **v4 (`3,870` qrels)** | 0.0508 `[0.0234, 0.0836]` | **0.1480** `[0.0989, 0.2040]` | 0.1472 `[0.1167, 0.1833]` | 0.0449 `[0.0254, 0.0664]` (`R@100`: **0.1728**) |

Paired v4 test comparisons (`n = 36`): `bm25_dedup_stop` vs `dense_minilm` `+0.0366` (`[+0.0067, +0.0690]`, `p = 0.017`); `hybrid_rrf_dedup_stop` vs `dense_minilm` `+0.0283` (`[+0.0058, +0.0571]`, `p = 0.033`). Shallow pool coverage remains the limiting factor even with v4 (`82%–94%` of top-10 unjudged).

---

## 11. MedCPT Cross-Encoder Cutoff Ablation (`trec_ct_2021`, Cache-Only)

Source: [trec_ct_2021_medcpt_cross_cutoff_ablation.json](./trec_ct_2021_medcpt_cross_cutoff_ablation.json) (exact top-100 permutation prefixes, `0` missing pairs; CPU timing projected at measured `2.66 pairs/s`).

| Cutoff `k` | Est. CPU `s/query` | Test `nDCG@10` (`n=45`) | Test `P@10` | Paired Diff vs Stage-1 (`0.4768`) | All-75 `nDCG@10` | All-75 `P@10` |
|---|---|---|---|---|---|---|
| Stage-1 (`hybrid_rrf_dedup_stop`) | — | 0.4768 `[0.4187, 0.5433]` | 0.2867 | — | 0.4710 | 0.2787 |
| `k = 10` | 3.76s | 0.4869 `[0.4291, 0.5481]` | 0.2867 | `+0.0101` `[-0.0084, +0.0263]`, `p = 0.257` | 0.4756 `[0.4272, 0.5256]` | 0.2787 |
| `k = 20` | 7.52s | 0.5471 `[0.4886, 0.6035]` | 0.3422 | `+0.0702` `[+0.0339, +0.1094]`, `p = 0.001` | **0.5181** `[0.4649, 0.5729]` | 0.3267 |
| **`k = 30`** | **11.28s** | **0.5566** `[0.5034, 0.6105]` | **0.3600** | **`+0.0798`** `[+0.0412, +0.1177]`, **`p = 0.001`** | 0.5151 `[0.4662, 0.5670]` | 0.3333 |
| `k = 50` | 18.80s | 0.5311 `[0.4755, 0.5886]` | 0.3422 | `+0.0543` `[+0.0143, +0.0921]`, `p = 0.007` | 0.5084 `[0.4575, 0.5580]` | 0.3373 |
| `k = 100` | 37.59s | 0.5238 `[0.4688, 0.5833]` | 0.3444 | `+0.0470` `[+0.0069, +0.0844]`, `p = 0.019` | 0.5003 `[0.4519, 0.5488]` | **0.3387** |

Reranking `k = 30` yields peak test `nDCG@10` (`+0.0798` over Stage-1, `+0.0328` over `k = 100`) at **3.3x lower CPU cost** (`11.28s` vs `37.59s/query`).

---

## 12. Production PostgreSQL (`pgvector` + SQL BM25) Hybrid Retrieval & Gap Analysis

Source: [trec_ct_2021_production_pgvector.json](./trec_ct_2021_production_pgvector.json) (`pgvector/pgvector:pg17`, `375,580` trials loaded via Alembic `0001..0009`, `limit = 100`, `SIMILARITY_THRESHOLD = 0.75`, `RETRIEVAL_MODE` default remains `"dense"`, exact pgvector scan matching migrated schema).

### Held-Out Test Split (`n = 45`): In-Memory Harness vs Production PostgreSQL Path

| Path / Config | Scope | `nDCG@10` (95% CI) | `P@10` (95% CI) | `Recall@100` (95% CI) | `MRR` (95% CI) | Latency `p50 / p95` |
|---|---|---|---|---|---|---|
| In-Memory `dense_minilm` | `top_k=500`, cached numpy | 0.3657 `[0.3069, 0.4224]` | 0.2356 | 0.2162 `[0.1613, 0.2702]` | 0.4815 | In-memory |
| **Prod `pgvector_dense`** | `MatchingService(limit=100)` | **0.3657** `[0.3069, 0.4224]` | 0.2356 `[0.1822, 0.2911]` | **0.2162** `[0.1613, 0.2702]` | 0.4813 `[0.3648, 0.5868]` | `965.06ms / 1062.65ms` |
| In-Memory `hybrid_rrf_dedup_stop` | `top_k=500`, incl. `eligibility_text` | 0.4768 `[0.4187, 0.5433]` | 0.2867 | 0.2453 `[0.1943, 0.2980]` | 0.4923 | In-memory |
| **Prod `pgvector_hybrid`** (`k=60` RRF) | `MatchingService(limit=100)` + SQL BM25 | **0.4232** `[0.3567, 0.4890]` | **0.2711** `[0.2089, 0.3311]` | **0.2447** `[0.1819, 0.3070]` | **0.5346** `[0.4254, 0.6565]` | `1740.28ms / 2114.32ms` |

- **Paired Test Comparisons (`n = 45`, uncorrected):**
  - `production_pgvector_hybrid` vs `production_pgvector_dense`: **`+0.0574`** (`[+0.0113, +0.1026]`, **`p = 0.021`**, excludes zero; `Recall@100` improves `0.2162 -> 0.2447`, matching in-memory `0.2453`).
  - `production_pgvector_dense` vs in-memory `dense_minilm`: `0.0000` (`[0.0, 0.0]`, `p = 1.0`) — exact database vector parity.
  - `production_pgvector_hybrid` vs in-memory `hybrid_rrf_dedup_stop`: `-0.0536` (`[-0.1067, +0.0027]`, `p = 0.0559`).

### Dev-Split Gap Analysis (`n = 30` Dev Topics Only; No Tuning on Test)

1. **Why naive `ts_rank_cd` / `ts_rank` failed on 375,580 trials:** Initial 47-term OR queries matched `194,491 / 375,580` rows via GIN, causing `ts_rank_cd(32)` cover-density scoring to take `13.76s–67s+` per query, while `ts_rank` lacked IDF weighting (`0.1110` norm=32 / `0.1718` norm=1 dev lexical `nDCG@10`, pulling hybrid to `0.3076`/`0.3432` — below `dense` `0.3514`).
2. **Isolation on dev (`n = 30`):** In-memory `bm25_dedup_stop` scores `0.4354` `nDCG@10` with full text vs `0.3537` when `eligibility_text` is excluded (`-0.0817` `nDCG@10` due to Alembic `0009`'s trigger indexing only `title, condition, brief_summary, phase, status`). Adding `pg_stats.most_common_elems` common-term pruning, a `DF_CAP=3000` bounded GIN probe for top-18 non-numeric rare lexemes, and pure-Postgres `unnest(search_vector)` BM25 raised dev hybrid to `0.3980` (`R@100 = 0.2228`) at `529.6ms` median lexical time, explaining the remaining `-0.0536` gap vs in-memory `hybrid_rrf_dedup_stop` on test.

---

## 13. Dev-Selected MedCPT Cross-Encoder Cutoff (`trec_ct_2021`, Harness)

Source: [trec_ct_2021_medcpt_cross_dev_selection.json](./trec_ct_2021_medcpt_cross_dev_selection.json) (cache-only exact top-100 permutation prefixes; **in-memory harness**, not production SQL path). Earlier Section 11 noted `k = 30` as peak on the `test` split; selecting `k` strictly on the `30` `dev` topics (`maximize dev nDCG@10`, tie-break: smaller `k`) picks **`k = 20`**.

| Cutoff `k` | Est. CPU `s/query` (`2.66 pairs/s`) | **Dev `nDCG@10` (`n=30`, selection)** | Dev `P@10` | **Test `nDCG@10` (`n=45`)** | Paired Test Diff vs Stage-1 (`0.4768`) | Selection Role |
|---|---|---|---|---|---|---|
| Stage-1 (`hybrid_rrf_dedup_stop`) | — | 0.4623 `[0.3774, 0.5439]` | 0.2667 | 0.4768 `[0.4187, 0.5433]` | — | Dev & Test baseline |
| `k = 10` | 3.76s | 0.4586 `[0.3733, 0.5405]` | 0.2667 | 0.4869 `[0.4291, 0.5481]` | `+0.0101` `[-0.0084, +0.0263]`, `p = 0.2567` | Dev candidate (Test curve *not used for selection*) |
| **`k = 20` (`dev-selected`)** | **7.52s** | **0.4748** `[0.3778, 0.5647]` | 0.3033 | **0.5471** `[0.4886, 0.6035]` | **`+0.0702`** `[+0.0339, +0.1094]`, **`p = 0.001`** | **Selected on Dev** (`All-75`: `0.5181`, `P@10`: `0.3267`) |
| `k = 30` | 11.28s | 0.4527 `[0.3653, 0.5355]` | 0.2933 | 0.5566 `[0.5034, 0.6105]` | `+0.0798` `[+0.0412, +0.1177]`, `p = 0.001` | Earlier Section 11 test-selected pick (Test curve *not used for selection*) |
| `k = 50` | 18.80s | 0.4745 `[0.3818, 0.5640]` | **0.3300** | 0.5311 `[0.4755, 0.5886]` | `+0.0543` `[+0.0143, +0.0921]`, `p = 0.007` | Dev candidate (Test curve *not used for selection*) |
| `k = 100` | 37.59s | 0.4651 `[0.3788, 0.5560]` | **0.3300** | 0.5238 `[0.4688, 0.5833]` | `+0.0470` `[+0.0069, +0.0844]`, `p = 0.019` | Dev candidate (Test curve *not used for selection*) |

---

## 14. Stage-2 Continuous Score Ranking AUROC (`gemini:gemini-2.5-flash`, Harness Cache)

Source: [stage2_auroc_ranking.json](./stage2_auroc_ranking.json) (exact Mann-Whitney AUROC awarding `0.5` credit to ties, `1,000`-resample bootstrap 95% CIs, balanced `Eligible` vs `Not Eligible` pairs from Stage-2 cache; `confidence` populated on `150/150` TREC and `100/100` SIGIR pairs).

| Dataset (`n` pairs) | Tier-Only AUROC (`Elig > Poss > NotElig`, 95% CI) | Tier + Confidence AUROC (95% CI) | Tier + Signed Confidence AUROC (95% CI) | Predicted Tier Counts (`Elig / NotElig`) |
|---|---|---|---|---|
| `trec_ct_2021` (`150`: `75 / 75`) | 0.7173 `[0.6558, 0.7764]` | **0.9024** `[0.8479, 0.9470]` | **0.9031** `[0.8491, 0.9473]` | `Elig`: `3 / 0`, `Poss`: `68 / 40`, `NotElig`: `4 / 35` |
| `sigir_2016` (`100`: `50 / 50`) | 0.7168 `[0.6416, 0.7880]` | **0.8534** `[0.7676, 0.9241]` | **0.8534** `[0.7676, 0.9241]` | `Elig`: `3 / 0`, `Poss`: `45 / 28`, `NotElig`: `2 / 22` |

Because discrete verdict accuracy is dominated by conservative `Possibly Eligible` abstentions (`72.0%`–`78.7%`), using the structured `confidence` field as a within-tier continuous ranking score raises `Eligible` vs `Not Eligible` discrimination from `0.717` to **`0.9031`** (TREC 2021) and **`0.8534`** (SIGIR 2016).

---

## 15. Stage-2 Prompt Calibration Experiment (`dev`, Harness — Blocked by Gemini Daily Quota)

Sources: [calibrated_prompt.py](../../evaluation/benchmarks/calibrated_prompt.py) (`stage2_calibrated_v1`, eval-only; production `TRIAL_MATCHING_PROMPT` unchanged) and [stage2_prompt_calibration.json](./stage2_prompt_calibration.json).

- **Completed Dev Arm — `trec_ct_2021` Baseline (`n = 90`, `45 Elig / 45 NotElig`):** `90/90` cached (`90` live calls, `10` retries: `429: 9`, `5xx: 1`, `timeout: 0`, `transport: 0`; `471,603` input / `39,271` output tokens; includes 1 validator fallback from Pydantic `string_too_long` on `reasoning`). Decided accuracy: **`0.9130`** `[0.7826, 1.0000]`, Macro-F1: `0.8083` `[0.4651, 1.0000]`, Overall exact accuracy: `0.2333`, Abstention rate: `0.7444` (`67/90`: `42` on `Eligible`, `25` on `Not Eligible`; Wilson 95% CI `[0.6456, 0.8233]`), False-positive `Eligible` on `Not Eligible`: **`1/45`** (`0.0222`, Wilson 95% CI `[0.0039, 0.1157]`), Grade-1 excluded recall as `Not Eligible`: `2/8` (`0.2500`, `[0.0715, 0.5907]`). Confusion matrix (`Elig / Poss / NotElig`): `Eligible -> [2, 42, 1]`, `Not Eligible -> [1, 25, 19]`.
- **Blocker:** `trec_ct_2021` dev variant completed `3/90` pairs before hitting Gemini Free Tier daily quota (`429 RESOURCE_EXHAUSTED`, metric `generativelanguage.googleapis.com/generate_content_free_tier_requests`, `limit: 500`, `retryDelay: 3936s`). Consequently, `trec_ct_2021 dev variant` (`87` remaining), `sigir_2016 dev baseline/variant` (`90 + 90`), and the gated `test-150` variant runs remain **BLOCKED** pending quota reset.

---

## 16. Production vs Harness Embedding Ingestion Fidelity (`trec_ct_2021`, `2,000`-Trial Sample)

Sources: [production_vs_harness_embedding_fidelity.json](./production_vs_harness_embedding_fidelity.json) and [RETRIEVAL_DESIGN.md](../../docs/RETRIEVAL_DESIGN.md).

Comparing `2,000` randomly sampled TREC CT 2021 trials (`seed = 42`, `all-MiniLM-L6-v2`) embedded via production [trial_service.py](../../services/ai-service/app/services/trial_service.py#L68-L104) (`TrialService._build_trial_embedding_text`) against cached harness vectors from `BenchmarkTrial.full_text()` yields cosine similarity **`mean = 0.9882`**, `std = 0.0116`, `p5 = 0.9764`, `p50 = 0.9906`, `p95 = 0.9957`, `min = 0.7270`, `max = 0.9979`. Note that `1,089` `(title, condition, phase)` key collisions exist across the `375,580` trials (harmless under unique UUID primary keys in production PostgreSQL).

---

## 17. HNSW Index Scaling, Filtered Query Trap, and Production Latency/Quality (`pgvector 0.8.5`)

Sources: [trec_ct_2021_hnsw_benchmark.json](./trec_ct_2021_hnsw_benchmark.json), Alembic [0010_add_hnsw_trial_embeddings.py](../../services/ai-service/alembic/versions/0010_add_hnsw_trial_embeddings.py), [matching_repository.py](../../services/ai-service/app/repositories/matching_repository.py), and [settings.py](../../services/ai-service/app/config/settings.py) (`HNSW_M=16`, `HNSW_EF_CONSTRUCTION=64`, `HNSW_EF_SEARCH=40`; defaults preserved).

### Corpus Scaling (`m = 16`, `ef_construction = 64`, `maintenance_work_mem = 1GB`, `LIMIT 100`)

| Corpus Size | Build Time | Index Size | Exact `p50 / p95` | `ef=20` `p50` (`R@10 / R@100`) | `ef=40` `p50` (`R@10 / R@100`, `min_rows`) | `ef=100` `p50` (`R@10 / R@100`, `min_rows`) | `ef=200` `p50` (`R@10 / R@100`) |
|---|---|---|---|---|---|---|---|
| `10,000` | 18.91s | 20 MB | 6.13ms / 8.65ms | 1.31ms (`0.9000 / 0.2007`) | 1.78ms (`0.9400 / 0.3996`, `40`) | 2.40ms (`0.9933 / 0.9420`, `100`) | 4.55ms (`0.9973 / 0.9792`) |
| `50,000` | 24.31s | 98 MB | 24.24ms / 31.90ms | 1.32ms (`0.9213 / 0.2003`) | 1.83ms (`0.9560 / 0.4003`, `40`) | 2.84ms (`0.9867 / 0.9413`, `100`) | 3.55ms (`0.9973 / 0.9763`) |
| `200,000` | 68.86s | 390 MB | 63.88ms / 78.17ms | 2.59ms (`0.8667 / 0.1975`) | 3.23ms (`0.9067 / 0.3943`, `40`) | 5.50ms (`0.9800 / 0.9168`, `100`) | 9.08ms (`0.9933 / 0.9619`) |
| **`375,580`** | **125.27s** | **733 MB** | **134.04ms / 164.08ms** | 2.98ms (`0.8413 / 0.1991`) | 4.15ms (`0.9173 / 0.3999`, `40`) | 7.69ms (`0.9680 / 0.9080`, `100`) | 10.29ms (`0.9853 / 0.9551`) |

- **`ef_search` vs `LIMIT 100` finding:** Under `hnsw.iterative_scan = off`, HNSW returns at most `ef_search` candidates, truncating `LIMIT 100` to `20`/`40` rows at `ef=20`/`ef=40` (`Recall@100` capped at `~0.20`/`~0.40` vs exact); setting `ef_search >= 100` restores full `100`-row results (`Recall@100 = 0.9080` at `ef=100`, `7.69ms`).

### 5-Hospital Filtered Query Trap (`375,580` Trials Partitioned `40/30/18/10/2%`)

Tested on the smallest (`HOSP_02`: `2%` = `7,510` rows) and largest (`HOSP_40`: `40%` = `150,240` rows) partitions with `ef_search = 40`, `LIMIT 100` (`SIMILARITY_THRESHOLD` join pattern):

| Partition | Exact Filtered `p50 / p95` | `natural_planner` (`iter_off`) | `hnsw_forced` (`iter_off`) | `hnsw_forced` (`strict_order`) | `hnsw_forced` (`relaxed_order`) |
|---|---|---|---|---|---|
| **`HOSP_02` (`2%`, `7,510` rows)** | 266.03ms / 352.56ms | 5.53ms (`R@10=0.0973`, `R@100=0.0097`, **`mean_rows=0.97`**) | 4.96ms (`R@10=0.0973`, `R@100=0.0097`, **`mean_rows=0.97`**) | 205.42ms (`R@10=0.8627`, `R@100=0.8553`, `100` rows) | 177.30ms (`R@10=0.9360`, `R@100=0.8968`, `100` rows) |
| **`HOSP_40` (`40%`, `150,240` rows)** | 349.32ms / 533.64ms | 5.59ms (`R@10=0.8867`, `R@100=0.1572`, `mean_rows=15.72`) | 5.38ms (`R@10=0.8867`, `R@100=0.1572`, `mean_rows=15.72`) | 22.74ms (`R@10=0.8880`, `R@100=0.8451`, `100` rows) | 18.36ms (`R@10=0.8920`, `R@100=0.9279`, `100` rows) |

PostgreSQL chose the HNSW `Nested Loop` in `natural_planner` even at `2%` selectivity (`HOSP_02`), returning `0.97` rows on average (`0` rows on some queries) when `hnsw.iterative_scan` was off; enabling pgvector `0.8.5` `hnsw.iterative_scan = relaxed_order` restored `100` rows with `0.9360` `R@10` (`HOSP_02`) and `0.9279` `R@100` (`HOSP_40`).

### Production `MatchingService` Held-Out Test Evaluation With HNSW (`n = 45`, `375,580` Trials)

| Production Config (`MatchingService(limit=100)`) | `nDCG@10` (`95% CI`) | `P@10` | `Recall@100` (`95% CI`) | `MRR` | Latency `p50 / p95` | Paired `nDCG@10` Diff vs Exact Counterpart |
|---|---|---|---|---|---|---|
| Exact `pgvector_dense` *(Sec. 12)* | 0.3657 `[0.3069, 0.4224]` | 0.2356 | 0.2162 `[0.1613, 0.2702]` | 0.4813 | 965.06ms / 1062.65ms | — |
| **`hnsw_dense_ef40`** | 0.3563 `[0.2943, 0.4189]` | 0.2244 | 0.1275 `[0.0871, 0.1684]` | 0.4780 | **187.00ms** / 644.68ms | `-0.0095` `[-0.0304, +0.0068]`, `p = 0.3167` |
| **`hnsw_dense_ef100`** | 0.3599 `[0.3005, 0.4182]` | 0.2244 | **0.2168** `[0.1601, 0.2711]` | 0.4815 | **168.76ms / 225.19ms** | `-0.0058` `[-0.0204, +0.0039]`, `p = 0.3746` |
| Exact `pgvector_hybrid` *(Sec. 12)* | 0.4232 `[0.3567, 0.4890]` | 0.2711 | 0.2447 `[0.1819, 0.3070]` | 0.5346 | 1740.28ms / 2114.32ms | — |
| **`hnsw_hybrid_ef40`** | 0.4176 `[0.3525, 0.4828]` | **0.2778** | 0.2398 `[0.1736, 0.3066]` | 0.5186 | **916.46ms** / 1245.47ms | `-0.0056` `[-0.0330, +0.0167]`, `p = 0.6823` (`+0.0614` vs HNSW dense, `p=0.016`) |
| **`hnsw_hybrid_ef100`** | **0.4218** `[0.3562, 0.4873]` | 0.2733 | **0.2431** `[0.1794, 0.3060]` | 0.5295 | **892.00ms** / 1177.34ms | `-0.0014` `[-0.0278, +0.0185]`, `p = 0.8961` (`+0.0618` vs HNSW dense, `p=0.015`) |

---

## 18. HNSW `iterative_scan` Fix Verification Through `MatchingService` & Compose Mount

Sources: [trec_ct_2021_hnsw_filtered_service_verification.json](./trec_ct_2021_hnsw_filtered_service_verification.json), [matching_repository.py](../../services/ai-service/app/repositories/matching_repository.py), [settings.py](../../services/ai-service/app/config/settings.py), and [docker-compose.yml](../../docker-compose.yml).

- **Production fix (`RETRIEVAL_MODE = "dense"` unchanged):** `HNSW_EF_SEARCH` default raised from `40` to **`100`** (and clamped to `max(HNSW_EF_SEARCH, limit, 1)`), and `HNSW_ITERATIVE_SCAN` (default **`"relaxed_order"`**) is applied transaction-locally (`set_config(..., true)`) whenever an HNSW index exists on `trial_embeddings`, a `hospital_id` filter is used, and `pg_extension.extversion >= 0.8` (`pgvector 0.8.5` verified).
- **Isolated fresh-container `MatchingService._retrieve_matching_criteria(limit=100)` verification (`375,580` trials split `40/30/18/10/2%` across 5 hospitals, Alembic `0010` active):**

| Hospital Partition | Exact `MatchingService` `p50 / p95` (`mean_rows`) | New-Default HNSW `MatchingService` `p50 / p95` (`mean_rows`) | Recall@10 vs Exact | Recall@100 vs Exact | Before Fix (`ef=40, iter=off`) |
|---|---|---|---|---|---|
| **`HOSP_02` (`2%`, `7,510` rows)** | 645.29ms / 749.41ms (`100.0`) | **224.97ms / 509.36ms (`100.0`)** | **0.9947** | **0.9000** | `mean_rows = 0.97`, `R@10 = 0.0973`, `R@100 = 0.0097` |
| **`HOSP_40` (`40%`, `150,240` rows)** | 1938.30ms / 2600.09ms (`100.0`) | **73.67ms / 102.67ms (`100.0`)** | **0.9867** | **0.9427** | `mean_rows = 15.72`, `R@10 = 0.8867`, `R@100 = 0.1572` |

*(Note: exact baseline rows had `enable_indexscan=off` + `enable_bitmapscan=off`, disabling B-tree join lookups on `criteria_embeddings` as well as vector index scans.)*

- **Container `/api/evaluation/summary` verification:** Added `./evaluation/results:/app/evaluation/results:ro` to `ai-service` in [docker-compose.yml](../../docker-compose.yml). Rebuilt `medmatch_v2-ai-service` and verified `GET /api/evaluation/summary` inside `docker compose run` returned **HTTP `200`** with `available = True`, `retrieval_rows = 12`, `stage2_rows = 2`, and `default_production_retrieval_mode = "dense"`.

---

## 19. `string_too_long` Validation Failure Investigation (`trec_ct_2021` Dev Baseline)

- **Offending cache entry:** `evaluation/.cache/llm/d874239b65b87ddd4797cd6abf99a2d898f87c01de09cc6fe09b3709cae7e874.json` (dev topic `7`, `NCT04123509`), raw `eligibility = "Possibly Eligible"`, `confidence = 0.85`, field **`EligibilityResponse.reasoning`** in [eligibility.py](../../services/ai-service/app/schemas/eligibility.py#L93-L97).
- **Length vs limit:** `13,707` characters vs `max_length = 3000`. Across all `394` cached items, non-failing `reasoning` strings (`393/394`) have median `430` chars, `p95 = 665` chars, `p99 = 1,253` chars, and maximum `1,722` chars. The single `13,707`-char outlier resulted from `gemini-2.5-flash` at `temperature = 0.0` entering a degenerate token-repetition loop (`"properly securely nicely safely..."`).
- **Assessment & recommendation:** This is a production reliability risk (`LLMService.evaluate_eligibility` passes `_LLMEligibilityItem` without `maxLength`, so uncaught repetition triggers `ValidationError` -> `InvalidLLMResponseError`, failing the API call), **not** a too-strict `max_length = 3000` limit. Validation was intentionally **not** loosened; the recommended production fix is bounding/handling degenerate repetition retries cleanly rather than accepting `13k`-char loop garbage.

---

## 20. Calibration Resume Blocker & Cache-Only Confidence-Threshold Analysis

Source: [stage2_confidence_threshold_analysis.json](./stage2_confidence_threshold_analysis.json).

- **Quota blocker:** Pre-flight check on Gemini Free Tier returned `429 RESOURCE_EXHAUSTED` (`quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier`, `limit: 500`, `retryDelay: 2223s`). Per quota gating, calibration runs `(i) trec_ct_2021 dev variant` (`87` pairs left after `3/90` cached), `(ii) sigir_2016 dev baseline/variant`, and `(4c) test-150` were not started.
- **Combined baseline false-`Eligible` rate across evaluated `Not Eligible` trials:** **`1 / 170`** (`0.59%`, Wilson 95% CI `[0.0010, 0.0326]`): `0 / 75` (`trec_ct_2021 test`) + `0 / 50` (`sigir_2016 test`) + `1 / 45` (`trec_ct_2021 dev baseline`, topic `27` / `NCT04269330`, gold relevance `0`), superseding the earlier `0 / 125` note in Section 8.
- **Dev confidence-threshold sweep (`trec_ct_2021 dev baseline`, `n = 90`: `45 Elig / 45 NotElig`):** Rule promotes schema-valid `Possibly Eligible` to `Eligible` when `confidence >= T`:

| Threshold / Rule (Dev `n=90`) | `Eligible` Prec (Wilson 95% CI) | `Eligible` Recall (Wilson 95% CI) | Auto-Decided Share | False-`Elig` on `Not Elig` |
|---|---|---|---|---|
| `verdict_only_baseline` (`no promotion`) | `0.6667` `[0.2077, 0.9385]` (`2/3`) | `0.0444` `[0.0123, 0.1483]` | `25.56%` (`23/90`) | **`1`** |
| `T >= 0.50` | `0.6515` `[0.5311, 0.7552]` (`43/66`) | `0.9556` `[0.8517, 0.9877]` | `95.56%` (`86/90`) | `23` |
| **`T >= 0.60` (Dev max-F1 = `0.7843`)** | `0.7018` `[0.5734, 0.8047]` (`40/57`) | `0.8889` `[0.7650, 0.9516]` | `85.56%` (`77/90`) | `17` |
| `T >= 0.70` | `0.7632` `[0.6079, 0.8701]` (`29/38`) | `0.6444` `[0.4984, 0.7678]` | `64.44%` (`58/90`) | `9` |
| `T >= 0.75` | `0.7714` `[0.6098, 0.8793]` (`27/35`) | `0.6000` `[0.4545, 0.7298]` | `61.11%` (`55/90`) | `8` |
| `T >= 0.80` | `0.7600` `[0.5657, 0.8850]` (`19/25`) | `0.4222` `[0.2897, 0.5670]` | `50.00%` (`45/90`) | `6` |
| `T >= 0.85` | **`0.7778`** `[0.4526, 0.9368]` (`7/9`) | `0.1556` `[0.0775, 0.2878]` | `32.22%` (`29/90`) | `2` |
| `T >= 0.90` / **`T >= 0.95` (Dev min-FP)** | `0.6667` `[0.2077, 0.9385]` (`2/3`) | `0.0444` `[0.0123, 0.1483]` | `25.56%` (`23/90`) | **`1`** |

- **Held-out 150-pair test cache evaluation (run once for dev-selected `T = 0.60` and `T = 0.95`):**
  - `trec_ct_2021` (`n=150`): `T = 0.60` -> `Prec = 0.7778` (`70/90`), `Recall = 0.9333` (`70/75`), `Auto = 86.00%` (`129/150`), False-`Elig` = **`20`**; `T = 0.95` (identical to baseline) -> `Prec = 1.0000` (`3/3`), `Recall = 0.0400` (`3/75`), `Auto = 28.00%` (`42/150`), False-`Elig` = **`0`**.
  - `sigir_2016` (`n=150`): `T = 0.60` -> `Prec = 0.4688` (`45/96`), `Recall = 0.9000` (`45/50`), `Auto = 82.67%` (`124/150`), False-`Elig` on `Not Eligible` = **`15`** (`51` vs all non-`Eligible`); `T = 0.95` (identical to baseline) -> `Prec = 0.7500` (`3/4`), `Recall = 0.0600` (`3/50`), `Auto = 21.33%` (`32/150`), False-`Elig` on `Not Eligible` = **`0`** (`1` vs gold `Possibly Eligible`).


