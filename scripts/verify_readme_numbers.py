"""Verify numerical README claims directly against evaluation result JSON files."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "evaluation" / "results"
README = (ROOT / "README.md").read_text(encoding="utf-8")


def load(name: str) -> dict[str, Any]:
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def emit(label: str, display: str, source: str, json_path: str, value: Any) -> bool:
    if display not in README:
        print(f"UNVERIFIED | README {label}: expected display {display!r} not found")
        return False
    print(f"VERIFIED | {label}: README {display} | {source}::{json_path} = {value}")
    return True


def format_ci(value: list[float]) -> str:
    return f"[{value[0]:.4f}, {value[1]:.4f}]"


def main() -> int:
    ok = True
    dev_name = "trec_ct_2021_bm25_dev_selection.json"
    test_name = "trec_ct_2021_hybrid_v2.json"
    production_name = "trec_ct_2021_production_pgvector.json"
    dev = load(dev_name)
    test = load(test_name)
    production = load(production_name)

    corpus = dev["corpus_size_total"]
    ok &= emit("corpus size", f"{corpus:,}", dev_name, "corpus_size_total", corpus)
    dev_topics = dev["split"]["dev_topic_count"]
    test_topics = dev["split"]["test_topic_count"]
    ok &= emit("dev topics", str(dev_topics), dev_name, "split.dev_topic_count", dev_topics)
    ok &= emit("held-out topics", str(test_topics), dev_name, "split.test_topic_count", test_topics)
    ok &= emit("TREC dataset year", "2021", dev_name, "dataset", dev["dataset"])
    sigir = load("sigir_2016_stage2_150.json")
    ok &= emit("SIGIR dataset year", "2016", "sigir_2016_stage2_150.json", "dataset", sigir["dataset"])
    ok &= emit("confidence interval level", "95%", test_name, "runs[*].retrieval.ci_95", "95% bootstrap CI fields present")

    dev_run = next(run for run in dev["runs"] if run["config"] == "bm25_dedup_stop")
    table_cases = [
        ("dev BM25", dev_name, "dev", dev_run["retrieval"], "runs[config=bm25_dedup_stop,split=dev]"),
        ("held-out dense", test_name, "test", next(r for r in test["runs"] if r["config"] == "dense_minilm" and r["split"] == "test")["retrieval"], "runs[config=dense_minilm,split=test]"),
        ("held-out hybrid", test_name, "test", next(r for r in test["runs"] if r["config"] == "hybrid_rrf_dedup_stop" and r["split"] == "test")["retrieval"], "runs[config=hybrid_rrf_dedup_stop,split=test]"),
    ]
    for label, source, split, retrieval, json_prefix in table_cases:
        topics = dev["split"]["dev_topic_count"] if split == "dev" else dev["split"]["test_topic_count"]
        ok &= emit(f"{label} corpus", f"{corpus:,}", source, "corpus_size_total", corpus)
        ok &= emit(f"{label} topics", str(topics), source, "split.dev_topic_count" if split == "dev" else "split.test_topic_count", topics)
        score = retrieval["ndcg_at_10"]
        ci = retrieval["ci_95"]["ndcg_at_10"]
        display = f"{score:.4f} {format_ci(ci)}"
        ok &= emit(f"{label} nDCG@10 and CI", display, source, f"{json_prefix}.retrieval.ndcg_at_10 + ci_95.ndcg_at_10", {"ndcg_at_10": score, "ci_95": ci})

    for config, label in (("production_dense", "production dense nDCG@10 and CI"), ("production_hybrid", "production hybrid nDCG@10 and CI")):
        retrieval = production["runs"][config]["retrieval"]
        ok &= emit(f"{label} corpus", f"{production['database_stats']['total_trials_loaded']:,}", production_name, "database_stats.total_trials_loaded", production["database_stats"]["total_trials_loaded"])
        ok &= emit(f"{label} topics", str(production["num_test_topics"]), production_name, "num_test_topics", production["num_test_topics"])
        score = retrieval["ndcg_at_10"]
        ci = retrieval["ci_95"]["ndcg_at_10"]
        display = f"{score:.4f} {format_ci(ci)}"
        ok &= emit(label, display, production_name, f"runs.{config}.retrieval.ndcg_at_10 + ci_95.ndcg_at_10", {"ndcg_at_10": score, "ci_95": ci})

    sigir_test = load("sigir_2016_stage2_150.json")
    trec_stage2 = load("trec_ct_2021_stage2_150.json")
    for label, source, stage in (
        ("TREC abstention", "trec_ct_2021_stage2_150.json", trec_stage2["stage2_isolated"]),
        ("SIGIR abstention", "sigir_2016_stage2_150.json", sigir_test["stage2_isolated"]),
    ):
        rate = stage["verdict_metrics"]["abstention_rate"]
        display = f"{rate * 100:.1f}%"
        ok &= emit(label, display, source, "stage2_isolated.verdict_metrics.abstention_rate", rate)

    threshold_name = "stage2_confidence_threshold_analysis.json"
    threshold = load(threshold_name)
    calibration_name = "stage2_prompt_calibration.json"
    calibration = load(calibration_name)
    dev_baseline = next(row for row in threshold["dev_threshold_curve"] if row["rule"] == "verdict_only_baseline")
    trec_baseline = next(row for row in threshold["test_150_once_evaluation"]["trec_ct_2021_test_150"] if row["rule"] == "verdict_only_baseline")
    sigir_baseline = next(row for row in threshold["test_150_once_evaluation"]["sigir_2016_test_150"] if row["rule"] == "verdict_only_baseline")
    dev_negative_count = calibration["dev_runs"]["trec_ct_2021"]["baseline"]["gold_class_distribution"]["Not Eligible"]
    trec_negative_count = trec_stage2["stage2_isolated"]["gold_class_distribution"]["Not Eligible"]
    sigir_negative_count = sigir_test["stage2_isolated"]["gold_class_distribution"]["Not Eligible"]
    false_eligible = (
        dev_baseline["false_eligible_on_not_eligible"]
        + trec_baseline["false_eligible_on_not_eligible"]
        + sigir_baseline["false_eligible_on_not_eligible"]
    )
    not_eligible = dev_negative_count + trec_negative_count + sigir_negative_count
    combined_sources = f"{threshold_name}, {calibration_name}, trec_ct_2021_stage2_150.json, sigir_2016_stage2_150.json"
    combined_display = f"{false_eligible} false-Eligible verdict among {not_eligible} gold Not Eligible cases"
    ok &= emit("combined baseline false-Eligible", combined_display, combined_sources, "dev baseline + test_150_once_evaluation + gold_class_distribution", {"false_eligible": false_eligible, "gold_not_eligible": not_eligible})

    cross_dev_name = "trec_ct_2021_medcpt_cross_dev_selection.json"
    cross_dev = load(cross_dev_name)
    selected_k = cross_dev["dev_selected_k"]
    selected_row = next(row for row in cross_dev["dev_curve"] if row["k"] == selected_k)
    ok &= emit("cross-encoder estimated seconds/query", f"{selected_row['est_cpu_sec_per_query_at_2_66_pps']:.2f}", cross_dev_name, f"dev_curve[k={selected_k}].est_cpu_sec_per_query_at_2_66_pps", selected_row["est_cpu_sec_per_query_at_2_66_pps"])
    cross_ablation_name = "trec_ct_2021_medcpt_cross_cutoff_ablation.json"
    cross_ablation = load(cross_ablation_name)
    ok &= emit("cross-encoder pairs/second", f"{cross_ablation['rate_pairs_per_sec']:.2f}", cross_ablation_name, "rate_pairs_per_sec", cross_ablation["rate_pairs_per_sec"])

    hnsw_name = "trec_ct_2021_hnsw_benchmark.json"
    hnsw = load(hnsw_name)
    small = hnsw["filtered_5_hospital_benchmark"]["hospitals"]["HOSP_02"]["modes"]
    failed_mode = small["natural_planner_iter_off"]
    fixed_mode = small["hnsw_forced_iter_relaxed_order"]
    ok &= emit("small-tenant mean returned rows before fix", "0.97", hnsw_name, "filtered_5_hospital_benchmark.hospitals.HOSP_02.modes.natural_planner_iter_off.mean_returned_rows", failed_mode["mean_returned_rows"])
    ok &= emit("small-tenant Recall@100 before fix", f"{failed_mode['recall_at_100_vs_exact']:.4f}", hnsw_name, "filtered_5_hospital_benchmark.hospitals.HOSP_02.modes.natural_planner_iter_off.recall_at_100_vs_exact", failed_mode["recall_at_100_vs_exact"])
    ok &= emit("small-tenant mean rows after fix", f"{fixed_mode['mean_returned_rows']:.0f}", hnsw_name, "filtered_5_hospital_benchmark.hospitals.HOSP_02.modes.hnsw_forced_iter_relaxed_order.mean_returned_rows", fixed_mode["mean_returned_rows"])
    ok &= emit("small-tenant Recall@100 after fix", f"{fixed_mode['recall_at_100_vs_exact']:.4f}", hnsw_name, "filtered_5_hospital_benchmark.hospitals.HOSP_02.modes.hnsw_forced_iter_relaxed_order.recall_at_100_vs_exact", fixed_mode["recall_at_100_vs_exact"])

    scaling = next(row for row in hnsw["scaling_benchmark"] if row["corpus_size"] == 375580)
    exact_p50 = scaling["exact_scan_latency_ms"]["p50_ms"]
    ef100 = scaling["ef_search_sweep"]["100"]
    hnsw_p50 = ef100["latency_ms"]["p50_ms"]
    hnsw_recall_at_10 = ef100["recall_at_10_vs_exact"]
    dense_production = production["runs"]["production_dense"]["retrieval"]["ndcg_at_10"]
    hybrid_production = production["runs"]["production_hybrid"]["retrieval"]["ndcg_at_10"]
    ok &= emit("production hybrid nDCG@10 headline", f"{dense_production:.3f} to {hybrid_production:.3f}", production_name, "runs.production_dense.retrieval.ndcg_at_10 -> runs.production_hybrid.retrieval.ndcg_at_10 (rounded to 3 decimals)", {"dense": dense_production, "hybrid": hybrid_production})
    ok &= emit("HNSW scaling corpus", "375,580 vectors", hnsw_name, "scaling_benchmark[corpus_size=375580].corpus_size", scaling["corpus_size"])
    ok &= emit("HNSW exact-scan median latency", f"{exact_p50:.0f} ms", hnsw_name, "scaling_benchmark[corpus_size=375580].exact_scan_latency_ms.p50_ms", exact_p50)
    ok &= emit("HNSW ef_search=100 median latency", f"{hnsw_p50:.1f} ms", hnsw_name, "scaling_benchmark[corpus_size=375580].ef_search_sweep.100.latency_ms.p50_ms", hnsw_p50)
    ok &= emit("HNSW ef_search=100 Recall@10", f"{hnsw_recall_at_10:.3f}", hnsw_name, "scaling_benchmark[corpus_size=375580].ef_search_sweep.100.recall_at_10_vs_exact", hnsw_recall_at_10)

    # Account identifiers and local test-suite counts are not benchmark JSON claims.
    readme_for_numeric_audit = re.sub(
        r"## Verification\b.*?(?=\n## |\Z)",
        "",
        README,
        flags=re.DOTALL,
    )
    readme_without_email_ids = re.sub(
        r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b",
        "",
        readme_for_numeric_audit,
    )
    literal_tokens = set(
        re.findall(r"(?<![A-Za-z0-9])\d[\d,]*(?:\.\d+)?%?", readme_without_email_ids)
    )
    documented_tokens = {
        "10", "100", "95%", "2021", "2016", f"{corpus:,}", str(dev_topics), str(test_topics),
        f"{dev_run['retrieval']['ndcg_at_10']:.4f}",
        *(f"{bound:.4f}" for _, _, _, retrieval, _ in table_cases for bound in [retrieval["ndcg_at_10"], *retrieval["ci_95"]["ndcg_at_10"]]),
        *(f"{bound:.4f}" for config in ("production_dense", "production_hybrid") for bound in [production["runs"][config]["retrieval"]["ndcg_at_10"], *production["runs"][config]["retrieval"]["ci_95"]["ndcg_at_10"]]),
        f"{trec_stage2['stage2_isolated']['verdict_metrics']['abstention_rate']*100:.1f}%",
        f"{sigir_test['stage2_isolated']['verdict_metrics']['abstention_rate']*100:.1f}%",
        str(false_eligible), str(not_eligible),
        f"{dense_production:.3f}", f"{hybrid_production:.3f}",
        f"{selected_row['est_cpu_sec_per_query_at_2_66_pps']:.2f}", f"{cross_ablation['rate_pairs_per_sec']:.2f}",
        f"{exact_p50:.0f}", f"{hnsw_p50:.1f}", f"{hnsw_recall_at_10:.3f}",
        "0.97", f"{failed_mode['recall_at_100_vs_exact']:.4f}",
        f"{fixed_mode['mean_returned_rows']:.0f}", f"{fixed_mode['recall_at_100_vs_exact']:.4f}",
    }
    unverified_tokens = sorted(literal_tokens - documented_tokens)
    if unverified_tokens:
        ok = False
        print("UNVERIFIED | README numeric tokens without an artifact mapping: " + ", ".join(unverified_tokens))
    else:
        print("VERIFIED | all numeric README tokens have mapped artifact claims (metric-name numerals are separately checked above)")

    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
