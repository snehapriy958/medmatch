# MedMatch Public Benchmark Evaluation

> **Notice:** MedMatch is clinical trial matching **decision support software**, not a medical device. All benchmark evaluations use synthetic or publicly available clinical trial collections.
>
> **Smoke-Test Note:** Results generated from `tiny_fixture` (`evaluation/results/smoke_test_*.json`) are **smoke tests only** to verify loaders, metrics, splits, and caching end-to-end. Never treat smoke-test numbers as benchmark performance claims.

## Production defaults and reported safety behavior

The AI service defaults to `RETRIEVAL_MODE=dense`; hybrid retrieval is opt-in. Criterion evidence grounding is disabled unless `EVIDENCE_GROUNDING_PROMPT_ENABLED=true`. The README's held-out benchmark summary reports model-declared abstention between 72.0% and 78.7% in balanced test caches and one false-Eligible verdict among 170 gold Not Eligible cases. These are evaluation results, not population estimates; see the linked result artifacts and verification script in [the root README](../README.md).

---

## 1. Supported Benchmarks & Manual Download Instructions

Place downloaded datasets under `evaluation/data/<benchmark_name>/` or set `MEDMATCH_EVAL_DATA_DIR=/path/to/benchmarks` (or pass `--data-dir` directly to the runner).

### A. TREC Clinical Trials 2021 (`trec_ct_2021`)
- **Official Source:** [TREC 2021 Clinical Trials Track](https://www.trec-cds.org/2021.html) (Roberts et al., NIST SP 500-335)
- **Qrel Semantics:** `0 = Not Relevant` (`Not Eligible`), `1 = Excluded (Ineligible)` (`Not Eligible`), `2 = Eligible` (`Eligible`)
- **Relevant for Recall@k / P@10 / MRR:** `qrel >= 2` (Eligible only). Because TREC CT averages **~74 eligible (`grade = 2`) trials per topic** (5,570 across 75 topics in 2021), Recall@10/20/50 is mathematically capped well below 1.0 even for an oracle ranker (`min(k, 74) / 74`); **nDCG@10** and **Recall@100** (alongside P@10 and Recall@500) are the headline retrieval metrics.
- **nDCG@10 Gain Scheme & Track Comparability:** `nDCG@10` uses **linear graded gains** `{0: 0, 1: 1, 2: 2}` with standard `rel / log2(rank + 1)` discounting (`trec_eval` / `ir_measures` convention, not exponential `2^rel - 1`). Primary benchmark metrics are evaluated on the **45 held-out test topics** (with a separate `"all_topics"` row over all 75 topics in the JSON); because of the 45-topic held-out split and corpus text projection (`title`, `condition`, `brief_summary`, `eligibility_text`), numbers are **not directly comparable to published TREC CT track overview numbers**.
- **Verdict Evaluation:** Evaluates binary `Eligible` vs `Not Eligible` on judged pairs (`decided_accuracy`, `decided_macro_f1`, `2x3` confusion matrix) and reports the rate of `"Possibly Eligible"` LLM outputs separately as `abstention_rate`.
- **Files needed:** `topics2021.xml`, `qrels2021.txt`, and `corpus/` (or `trials/` / `ClinicalTrials.2021-04-27.trials/` / `corpus.jsonl`).

### B. TREC Clinical Trials 2022 (`trec_ct_2022`)
- **Official Source:** [TREC 2022 Clinical Trials Track](https://www.trec-cds.org/2022.html) (Roberts et al., NIST SP 500-338)
- **Qrel Semantics, Retrieval Threshold & Verdict Evaluation:** Identical to TREC CT 2021 (`qrel >= 2` relevant; binary `Eligible` vs `Not Eligible` + separate `abstention_rate`).
- **Files needed:** `topics2022.xml`, `qrels2022.txt`, and `corpus/` (or `trials/` / `corpus.jsonl`).

### C. SIGIR 2016 Patient-to-Trial Collection (`sigir_2016`)
- **Official Source:** Koopman & Zuccon (SIGIR 2016), *"A Test Collection for Matching Patients to Clinical Trials"* — [CSIRO DAP `csiro:17152`](https://data.csiro.au/collection/csiro:17152) (DOI: `10.4225/08/5714557510C17`)
- **Qrel Semantics (3-point clinical referral scale):**
  - `0` = *"Would not refer this patient for this clinical trial"* -> `Not Eligible`
  - `1` = *"Would consider referring this patient to this clinical trial upon further investigation"* -> `Possibly Eligible`
  - `2` = *"Highly likely to refer this patient for this clinical trial"* -> `Eligible`
- **Relevant for Recall@k / MRR:** `qrel >= 1` (`Would consider` or `Highly likely to refer`); `nDCG@10` uses graded `{0, 1, 2}`.
- **Verdict Evaluation:** Full 3-class (`Eligible` / `Possibly Eligible` / `Not Eligible`) accuracy, macro-F1, and `3x3` confusion matrix.
- **Files needed:** `topics-2014_2015-description.topics` (or `.xml`), `qrels-clinical_trials.txt`, and `corpus/` (or `corpus.jsonl`).

---

## 2. Running the Benchmark Harness

### Loader smoke check (validate local dataset directory before running)
```bash
python -m evaluation.benchmarks.check_loader \
  --dataset trec_ct_2021 \
  --data-dir /path/to/trec_ct_2021
```
Prints topic, trial, qrel, and label distributions, failing loudly on malformed XML, malformed qrels, or zero corpus/topic overlap.

### Retrieval-only smoke test (includes 95% bootstrap CIs and dev threshold sweep)
```bash
services/ai-service/.venv/Scripts/python.exe -m evaluation.benchmarks.run_benchmark \
  --dataset tiny_fixture \
  --configs bm25 dense_minilm hybrid_rrf dense_medcpt \
  --output evaluation/results/smoke_test_1c.json
```

### Full retrieval + LLM reasoning evaluation on TREC CT or SIGIR 2016
```bash
# Gemini free-tier friendly defaults (--max-topics 20, 10 RPM rate limit, disk cache)
python -m evaluation.benchmarks.run_benchmark \
  --dataset sigir_2016 \
  --data-dir /path/to/sigir_2016 \
  --configs bm25 dense_minilm hybrid_rrf \
  --with-llm \
  --llm-provider gemini \
  --max-topics 20 \
  --llm-rpm 10 \
  --output evaluation/results/sigir_2016_1c.json

# Or switch to local Ollama via environment variable
EVAL_LLM_PROVIDER=ollama OLLAMA_MODEL=llama3.1 python -m evaluation.benchmarks.run_benchmark \
  --dataset trec_ct_2021 \
  --data-dir /path/to/trec_ct_2021 \
  --with-llm \
  --max-topics 20 \
  --output evaluation/results/trec_ct_2021_1c.json
```

### Key Options & Free-Tier Safeguards
- **Fixed Dev/Test Split & Topic Scope:** Seeded split persisted to `evaluation/splits/<dataset>_split_seed<seed>.json`. `SIMILARITY_THRESHOLD` sweep runs on **dev only** (dense retrieval cosine distance `1 - cos_sim <= threshold`); retrieval-only configs evaluate **all** test topics, while `--max-topics N` (default `20`) caps only LLM runs.
- **Stage-2 Isolated Mode & Resumable Checkpoints:** With `--with-llm`, `--stage2-isolated-size N` (default `150`) evaluates a seeded class-balanced sample of gold-judged pairs in a separate `stage2_isolated` block alongside end-to-end `runs` (with 95% bootstrap CIs for accuracy, macro-F1, and per-class recall). Because the Stage-2 isolated sample is class-balanced, accuracy does not reflect real-world prevalence; per-class recall and macro-F1 are the headline numbers. Predictions flush incrementally to `<output>.checkpoint.jsonl` keyed on `(mode, config, topic_id, trial_id, model, temperature, schema_hash, prompt_hash)` so interrupted runs resume safely.
- **LLM Disk Cache & Rate Limit:** Every LLM request is cached under `evaluation/.cache/llm/` keyed on `SHA-256(provider:model + temperature + response_schema_hash + prompt)` so reruns make zero API calls. Live calls enforce `--llm-rpm` pacing and exponential backoff on 429/transient errors.

---

## 3. Evaluation Caveats & Quota Notes

- **`per_topic` End-to-End Pool Caveat:** In `per_topic` mode, Stage-2 LLM evaluation filters Stage-1 retrieved candidates down to judged trials only (`trial_id` present in qrels). As a result, end-to-end re-ranking numbers are easier than production, where unjudged trials are also in the candidate pool.
- **Stage-2 Isolated Quota Cost:** Stage-2 isolated mode makes **1 LLM call per `(topic, trial)` pair** — **150 calls** at the default `--stage2-isolated-size 150`. Check your provider's current free-tier daily request limit (RPD) before running; checkpointing (`*.checkpoint.jsonl`) and disk caching (`evaluation/.cache/llm/`) allow resuming across daily cutoffs.
- **Data Contamination Caveat:** ClinicalTrials.gov protocols, TREC CT topics, and SIGIR 2016 topics are public datasets, so pretrained LLMs may have seen related text during pretraining.

---

## 4. Eval vs Production Abstention

While evaluation imports and executes the same production validators (`LLMService.parse_eligibility_results` and `validate_llm_trial_results`), the eval wrapper (`_validate_with_production`) intentionally differs from `MatchingService.evaluate_eligibility` in three ways so pair-level metrics remain measurable:

1. **Collapsed vs. Per-Trial Abstention Shape:** On a `ValueError` from `validate_llm_trial_results` (hallucinated, duplicate, or omitted trial IDs), production returns a single collapsed `EligibilityEvaluationResponse(results=[EligibilityResponse(eligibility=EligibilityStatus.POSSIBLY_ELIGIBLE, confidence=0.0, trial_ids_evaluated=[], ...)])`. In eval, `_validate_with_production` returns `{tid: "Possibly Eligible"}` for every expected `trial_id` in that call so every pair is scored in `verdict_metrics` and `abstention_rate`.
2. **`InvalidLLMResponseError` Propagation vs. Abstention:** In production, `InvalidLLMResponseError` from `LLMService.evaluate_eligibility` propagates to the caller and increments `MATCH_FAILURE` (it is not converted to `POSSIBLY_ELIGIBLE`). In eval, `_validate_with_production` catches `(InvalidLLMResponseError, ValueError)` and records `"Possibly Eligible"` abstentions for both.
3. **Logging & Prometheus Metrics:** `LLMService.parse_eligibility_results` and `validate_llm_trial_results` emit their standard `logger.error(...)` entries in both environments, but eval bypasses `MatchingService.evaluate_eligibility`'s `logger.warning("LLM eligibility response failed trial validation...")`, audit logging, and `MATCH_SUCCESS` / `MATCH_FAILURE` counters.

**Important:** Because of (1) and (2) — and because eval models may abstain on ambiguous protocols — **the eval `abstention_rate` is not the production failure rate**.
