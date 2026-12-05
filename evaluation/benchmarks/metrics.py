"""Retrieval and eligibility verdict metrics with bootstrap CIs for public benchmarks."""

from __future__ import annotations

import math
import random
from typing import Any, Iterable, Sequence

from evaluation.benchmarks.models import VERDICT_LABELS, DatasetSpec


def recall_at_k(ranked_ids: Sequence[str], relevant_ids: set[str], k: int) -> float:
    """Compute Recall@k for a single query."""
    if k <= 0 or not relevant_ids:
        return 0.0
    hits = sum(1 for doc_id in ranked_ids[:k] if doc_id in relevant_ids)
    return hits / float(len(relevant_ids))


def precision_at_k(ranked_ids: Sequence[str], relevant_ids: set[str], k: int) -> float:
    """Compute Precision@k for a single query (hits in top-k divided by k)."""
    if k <= 0 or not relevant_ids:
        return 0.0
    hits = sum(1 for doc_id in ranked_ids[:k] if doc_id in relevant_ids)
    return hits / float(k)


def reciprocal_rank(ranked_ids: Sequence[str], relevant_ids: set[str]) -> float:
    """Compute Reciprocal Rank (1 / rank of first relevant hit) for a single query."""
    if not relevant_ids:
        return 0.0
    for rank, doc_id in enumerate(ranked_ids, start=1):
        if doc_id in relevant_ids:
            return 1.0 / float(rank)
    return 0.0


def ndcg_at_k(ranked_ids: Sequence[str], qrel_grades: dict[str, int], k: int = 10) -> float:
    """Compute graded nDCG@k matching trec_eval / pytrec_eval / ir_measures: rel / log2(rank + 1)."""
    if k <= 0 or not qrel_grades:
        return 0.0

    positive_grades = sorted((max(0, rel) for rel in qrel_grades.values() if rel > 0), reverse=True)
    if not positive_grades:
        return 0.0

    dcg = 0.0
    for rank, doc_id in enumerate(ranked_ids[:k], start=1):
        rel = max(0, qrel_grades.get(doc_id, 0))
        if rel > 0:
            dcg += float(rel) / math.log2(rank + 1)

    idcg = 0.0
    for rank, rel in enumerate(positive_grades[:k], start=1):
        idcg += float(rel) / math.log2(rank + 1)

    return (dcg / idcg) if idcg > 0.0 else 0.0


def bootstrap_ci_95(
    values: Sequence[float],
    n_resamples: int = 1000,
    seed: int = 42,
) -> list[float]:
    """Compute non-parametric percentile 95% bootstrap CI [low, high] over per-topic values."""
    n = len(values)
    if n == 0:
        return [0.0, 0.0]
    if n == 1:
        val = round(float(values[0]), 4)
        return [val, val]

    rng = random.Random(seed)
    means: list[float] = []
    for _ in range(n_resamples):
        sample = [values[rng.randrange(n)] for _ in range(n)]
        means.append(sum(sample) / float(n))
    means.sort()
    low_idx = int(0.025 * (n_resamples - 1))
    high_idx = int(0.975 * (n_resamples - 1))
    return [round(means[low_idx], 4), round(means[high_idx], 4)]


def compute_retrieval_metrics(
    ranked_by_topic: dict[str, Sequence[str]],
    qrels_by_topic: dict[str, dict[str, int]],
    ks: Iterable[int] = (10, 20, 50, 100, 500),
    min_relevance: int = 2,
    bootstrap_resamples: int = 1000,
    bootstrap_seed: int = 42,
) -> dict[str, Any]:
    """Compute Recall@k, P@10, nDCG@10, MRR, per-topic breakdowns, and 95% bootstrap CIs."""
    k_list = tuple(ks)
    recall_per_query: dict[int, list[float]] = {k: [] for k in k_list}
    p10_per_query: list[float] = []
    ndcg10_per_query: list[float] = []
    mrr_per_query: list[float] = []
    per_topic: dict[str, dict[str, Any]] = {}

    for topic_id in sorted(qrels_by_topic.keys()):
        grades = qrels_by_topic[topic_id]
        ranked = ranked_by_topic.get(topic_id, [])
        ndcg10_val: float | None = None
        if any(rel > 0 for rel in grades.values()):
            ndcg10_val = ndcg_at_k(ranked, grades, k=10)
            ndcg10_per_query.append(ndcg10_val)

        relevant_ids = {tid for tid, rel in grades.items() if rel >= min_relevance}
        if not relevant_ids:
            if ndcg10_val is not None:
                per_topic[topic_id] = {
                    "eligible_count": 0,
                    "ndcg_at_10": round(ndcg10_val, 4),
                }
            continue

        topic_recalls: dict[str, float] = {}
        for k in k_list:
            r_k = recall_at_k(ranked, relevant_ids, k)
            recall_per_query[k].append(r_k)
            topic_recalls[f"recall_at_{k}"] = round(r_k, 4)

        p10_val = precision_at_k(ranked, relevant_ids, k=10)
        rr_val = reciprocal_rank(ranked, relevant_ids)
        p10_per_query.append(p10_val)
        mrr_per_query.append(rr_val)

        per_topic[topic_id] = {
            "eligible_count": len(relevant_ids),
            "ranked_count": len(ranked),
            "precision_at_10": round(p10_val, 4),
            "ndcg_at_10": round(ndcg10_val, 4) if ndcg10_val is not None else 0.0,
            "reciprocal_rank": round(rr_val, 4),
            **topic_recalls,
        }

    evaluated_queries = len(mrr_per_query)
    ndcg_queries = len(ndcg10_per_query)

    metrics: dict[str, Any] = {}
    ci_95: dict[str, list[float]] = {}

    if evaluated_queries == 0:
        for k in k_list:
            metrics[f"recall_at_{k}"] = 0.0
            ci_95[f"recall_at_{k}"] = [0.0, 0.0]
        metrics["precision_at_10"] = 0.0
        ci_95["precision_at_10"] = [0.0, 0.0]
        metrics["mrr"] = 0.0
        ci_95["mrr"] = [0.0, 0.0]
    else:
        for k in k_list:
            vals = recall_per_query[k]
            metrics[f"recall_at_{k}"] = round(sum(vals) / float(evaluated_queries), 4)
            ci_95[f"recall_at_{k}"] = bootstrap_ci_95(
                vals, n_resamples=bootstrap_resamples, seed=bootstrap_seed
            )
        metrics["precision_at_10"] = round(sum(p10_per_query) / float(evaluated_queries), 4)
        ci_95["precision_at_10"] = bootstrap_ci_95(
            p10_per_query, n_resamples=bootstrap_resamples, seed=bootstrap_seed
        )
        metrics["mrr"] = round(sum(mrr_per_query) / float(evaluated_queries), 4)
        ci_95["mrr"] = bootstrap_ci_95(
            mrr_per_query, n_resamples=bootstrap_resamples, seed=bootstrap_seed
        )

    if ndcg_queries == 0:
        metrics["ndcg_at_10"] = 0.0
        ci_95["ndcg_at_10"] = [0.0, 0.0]
    else:
        metrics["ndcg_at_10"] = round(sum(ndcg10_per_query) / float(ndcg_queries), 4)
        ci_95["ndcg_at_10"] = bootstrap_ci_95(
            ndcg10_per_query, n_resamples=bootstrap_resamples, seed=bootstrap_seed
        )

    metrics["ci_95"] = ci_95
    metrics["bootstrap_resamples"] = bootstrap_resamples
    metrics["evaluated_queries"] = evaluated_queries
    metrics["ndcg_evaluated_queries"] = ndcg_queries
    metrics["min_relevance"] = min_relevance
    metrics["per_topic"] = per_topic
    return metrics


def _classification_summary(
    y_true: Sequence[str],
    y_pred: Sequence[str],
    row_labels: Sequence[str],
    col_labels: Sequence[str],
    f1_labels: Sequence[str],
) -> dict[str, Any]:
    matrix_dict: dict[str, dict[str, int]] = {
        actual: {pred: 0 for pred in col_labels} for actual in row_labels
    }
    total = len(y_true)
    correct = 0
    for yt, yp in zip(y_true, y_pred):
        if yt == yp:
            correct += 1
        if yt in matrix_dict and yp in matrix_dict[yt]:
            matrix_dict[yt][yp] += 1

    per_class: dict[str, dict[str, Any]] = {}
    f1_values: list[float] = []
    for lbl in f1_labels:
        tp = matrix_dict.get(lbl, {}).get(lbl, 0)
        fp = sum(matrix_dict[other].get(lbl, 0) for other in row_labels if other != lbl)
        fn = sum(matrix_dict[lbl][other] for other in col_labels if other != lbl)
        support = sum(matrix_dict.get(lbl, {}).values())

        precision = tp / float(tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / float(tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2.0 * precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0
        f1_values.append(f1)
        per_class[lbl] = {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "support": support,
        }

    accuracy = (correct / float(total)) if total > 0 else 0.0
    macro_f1 = (sum(f1_values) / float(len(f1_labels))) if f1_labels else 0.0
    matrix_rows = [[matrix_dict[row][col] for col in col_labels] for row in row_labels]
    return {
        "accuracy": round(accuracy, 4),
        "macro_f1": round(macro_f1, 4),
        "total": total,
        "row_labels": list(row_labels),
        "col_labels": list(col_labels),
        "per_class": per_class,
        "confusion_matrix": matrix_rows,
        "confusion_matrix_dict": matrix_dict,
    }


def compute_verdict_metrics(
    y_true: Sequence[str],
    y_pred: Sequence[str],
    labels: Sequence[str] = VERDICT_LABELS,
    dataset_spec: DatasetSpec | None = None,
) -> dict[str, Any]:
    """Compute verdict accuracy, macro-F1, and confusion matrix.

    - For 3-class datasets (e.g. SIGIR 2016: 0=Not Eligible, 1=Possibly Eligible, 2=Eligible):
      computes full 3-class accuracy, macro-F1, and 3x3 confusion matrix.
    - For 2-class datasets (e.g. TREC CT 2021/2022: Eligible vs Not Eligible):
      evaluates Eligible vs Not Eligible on decided pairs, reports overall accuracy,
      decided accuracy/macro-F1, 2x3 confusion matrix (rows: Eligible/Not Eligible,
      cols: Eligible/Possibly Eligible/Not Eligible), and reports the rate of
      "Possibly Eligible" LLM outputs separately as `abstention_rate`.
    """
    if len(y_true) != len(y_pred):
        raise ValueError(
            f"Length mismatch between y_true ({len(y_true)}) and y_pred ({len(y_pred)})."
        )

    if dataset_spec is not None and not dataset_spec.supports_three_class_verdicts:
        binary_classes = list(dataset_spec.supported_verdict_classes)  # ("Eligible", "Not Eligible")
        total = len(y_true)
        abstention_count = sum(1 for yp in y_pred if yp == "Possibly Eligible")
        abstained_on_eligible = sum(
            1 for yt, yp in zip(y_true, y_pred) if yt == "Eligible" and yp == "Possibly Eligible"
        )
        abstained_on_not_eligible = sum(
            1 for yt, yp in zip(y_true, y_pred) if yt == "Not Eligible" and yp == "Possibly Eligible"
        )

        decided_pairs = [
            (yt, yp) for yt, yp in zip(y_true, y_pred) if yp in binary_classes
        ]
        decided_true = [yt for yt, _ in decided_pairs]
        decided_pred = [yp for _, yp in decided_pairs]

        decided_summary = _classification_summary(
            y_true=decided_true,
            y_pred=decided_pred,
            row_labels=binary_classes,
            col_labels=binary_classes,
            f1_labels=binary_classes,
        )
        full_matrix = _classification_summary(
            y_true=y_true,
            y_pred=y_pred,
            row_labels=binary_classes,
            col_labels=list(VERDICT_LABELS),
            f1_labels=binary_classes,
        )

        return {
            "mode": "binary_with_abstention",
            "skipped": False,
            "total": total,
            "decided_count": len(decided_pairs),
            "abstention_count": abstention_count,
            "abstention_rate": round((abstention_count / float(total)) if total > 0 else 0.0, 4),
            "abstention_breakdown": {
                "on_eligible": abstained_on_eligible,
                "on_not_eligible": abstained_on_not_eligible,
            },
            "accuracy": decided_summary["accuracy"],
            "macro_f1": decided_summary["macro_f1"],
            "overall_exact_accuracy": full_matrix["accuracy"],
            "labels": binary_classes,
            "per_class": decided_summary["per_class"],
            "confusion_matrix": full_matrix["confusion_matrix"],
            "confusion_matrix_row_labels": full_matrix["row_labels"],
            "confusion_matrix_col_labels": full_matrix["col_labels"],
            "confusion_matrix_dict": full_matrix["confusion_matrix_dict"],
        }

    label_list = list(labels)
    res = _classification_summary(
        y_true=y_true,
        y_pred=y_pred,
        row_labels=label_list,
        col_labels=label_list,
        f1_labels=label_list,
    )
    total = len(y_true)
    abstention_count = sum(1 for yp in y_pred if yp == "Possibly Eligible")
    res["mode"] = "three_class"
    res["skipped"] = False
    res["labels"] = label_list
    res["abstention_count"] = abstention_count
    res["abstention_rate"] = round((abstention_count / float(total)) if total > 0 else 0.0, 4)
    return res


def _percentile_ci_95(samples: list[float]) -> list[float]:
    if not samples:
        return [0.0, 0.0]
    ordered = sorted(samples)
    low_idx = int(0.025 * (len(ordered) - 1))
    high_idx = int(0.975 * (len(ordered) - 1))
    return [round(ordered[low_idx], 4), round(ordered[high_idx], 4)]


def bootstrap_verdict_cis(
    y_true: Sequence[str],
    y_pred: Sequence[str],
    dataset_spec: DatasetSpec | None = None,
    n_resamples: int = 1000,
    seed: int = 42,
) -> dict[str, Any]:
    """Compute 95% bootstrap CIs for accuracy (via bootstrap_ci_95), macro_f1, and per-class recall."""
    is_binary = dataset_spec is not None and not dataset_spec.supports_three_class_verdicts
    target_labels = (
        list(dataset_spec.supported_verdict_classes)
        if is_binary and dataset_spec is not None
        else list(VERDICT_LABELS)
    )
    pairs = (
        [(yt, yp) for yt, yp in zip(y_true, y_pred) if yp in target_labels]
        if is_binary
        else list(zip(y_true, y_pred))
    )
    n = len(pairs)
    if n == 0:
        return {
            "accuracy": [0.0, 0.0],
            "macro_f1": [0.0, 0.0],
            "per_class_recall": {lbl: [0.0, 0.0] for lbl in target_labels},
            "bootstrap_resamples": n_resamples,
        }

    acc_indicators = [1.0 if yt == yp else 0.0 for yt, yp in pairs]
    acc_ci = bootstrap_ci_95(acc_indicators, n_resamples=n_resamples, seed=seed)

    rng = random.Random(seed)
    macro_f1_samples: list[float] = []
    recall_samples: dict[str, list[float]] = {lbl: [] for lbl in target_labels}

    for _ in range(n_resamples):
        sample = [pairs[rng.randrange(n)] for _ in range(n)]
        s_true = [yt for yt, _ in sample]
        s_pred = [yp for _, yp in sample]
        summary = _classification_summary(
            y_true=s_true,
            y_pred=s_pred,
            row_labels=target_labels,
            col_labels=target_labels,
            f1_labels=target_labels,
        )
        macro_f1_samples.append(summary["macro_f1"])
        for lbl in target_labels:
            recall_samples[lbl].append(summary["per_class"][lbl]["recall"])

    return {
        "accuracy": acc_ci,
        "macro_f1": _percentile_ci_95(macro_f1_samples),
        "per_class_recall": {
            lbl: _percentile_ci_95(recall_samples[lbl]) for lbl in target_labels
        },
        "bootstrap_resamples": n_resamples,
    }


def _extract_ndcg_map(scores_or_per_topic: dict[str, Any]) -> dict[str, float]:
    out: dict[str, float] = {}
    for tid, val in scores_or_per_topic.items():
        if isinstance(val, dict):
            if "ndcg_at_10" in val:
                out[tid] = float(val["ndcg_at_10"])
        else:
            out[tid] = float(val)
    return out


def paired_bootstrap_ndcg10(
    scores_a: dict[str, Any],
    scores_b: dict[str, Any],
    config_a: str = "config_a",
    config_b: str = "config_b",
    n_resamples: int = 1000,
    seed: int = 42,
) -> dict[str, Any]:
    """Paired bootstrap test comparing per-topic nDCG@10 between two configs (A - B)."""
    map_a = _extract_ndcg_map(scores_a)
    map_b = _extract_ndcg_map(scores_b)
    common_topics = sorted(set(map_a.keys()) & set(map_b.keys()))
    n = len(common_topics)
    if n == 0:
        return {
            "config_a": config_a,
            "config_b": config_b,
            "metric": "ndcg_at_10",
            "num_topics": 0,
            "mean_a": 0.0,
            "mean_b": 0.0,
            "mean_diff": 0.0,
            "ci_95": [0.0, 0.0],
            "ci_excludes_zero": False,
            "p_value": 1.0,
            "bootstrap_resamples": n_resamples,
            "per_topic_diff": {},
        }

    vals_a = [map_a[t] for t in common_topics]
    vals_b = [map_b[t] for t in common_topics]
    diffs = [a - b for a, b in zip(vals_a, vals_b)]
    mean_a = sum(vals_a) / float(n)
    mean_b = sum(vals_b) / float(n)
    mean_diff = sum(diffs) / float(n)

    rng = random.Random(seed)
    boot_means: list[float] = []
    for _ in range(n_resamples):
        sample = [diffs[rng.randrange(n)] for _ in range(n)]
        boot_means.append(sum(sample) / float(n))

    ci_lo, ci_hi = _percentile_ci_95(boot_means)
    # Two-sided shifted paired bootstrap p-value under H0: E[diff] = 0
    extreme = sum(1 for bm in boot_means if abs(bm - mean_diff) >= abs(mean_diff) - 1e-12)
    p_value = (extreme + 1) / float(n_resamples + 1)

    return {
        "config_a": config_a,
        "config_b": config_b,
        "metric": "ndcg_at_10",
        "num_topics": n,
        "mean_a": round(mean_a, 4),
        "mean_b": round(mean_b, 4),
        "mean_diff": round(mean_diff, 4),
        "ci_95": [ci_lo, ci_hi],
        "ci_excludes_zero": bool(ci_lo > 0.0 or ci_hi < 0.0),
        "p_value": round(p_value, 4),
        "bootstrap_resamples": n_resamples,
        "per_topic_diff": {t: round(d, 4) for t, d in zip(common_topics, diffs)},
    }
