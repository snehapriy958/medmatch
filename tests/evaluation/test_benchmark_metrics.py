"""Hand-computed, ir_measures/pytrec_eval parity, bootstrap CI, and verdict metric tests."""

from __future__ import annotations

import math

import ir_measures
import pytest
import pytrec_eval

from evaluation.benchmarks.loaders import load_benchmark
from evaluation.benchmarks.metrics import (
    bootstrap_ci_95,
    bootstrap_verdict_cis,
    compute_retrieval_metrics,
    compute_verdict_metrics,
    ndcg_at_k,
    paired_bootstrap_ndcg10,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)
from evaluation.benchmarks.models import (
    VERDICT_LABELS,
    get_dataset_spec,
    relevance_to_verdict,
)


def test_recall_at_k_hand_computed():
    q1_ranked = [f"D{i}" for i in range(1, 550)]
    q1_rel = {"D1", "D15", "D120"}
    assert recall_at_k(q1_ranked, q1_rel, 10) == pytest.approx(1.0 / 3.0)
    assert recall_at_k(q1_ranked, q1_rel, 20) == pytest.approx(2.0 / 3.0)
    assert recall_at_k(q1_ranked, q1_rel, 50) == pytest.approx(2.0 / 3.0)
    assert recall_at_k(q1_ranked, q1_rel, 100) == pytest.approx(2.0 / 3.0)
    assert recall_at_k(q1_ranked, q1_rel, 500) == pytest.approx(1.0)
    assert precision_at_k(q1_ranked, q1_rel, 10) == pytest.approx(0.1)

    q2_ranked = [f"D{i}" for i in range(1, 550)]
    q2_rel = {"D30", "D520"}
    assert recall_at_k(q2_ranked, q2_rel, 10) == pytest.approx(0.0)
    assert recall_at_k(q2_ranked, q2_rel, 20) == pytest.approx(0.0)
    assert recall_at_k(q2_ranked, q2_rel, 50) == pytest.approx(0.5)
    assert recall_at_k(q2_ranked, q2_rel, 100) == pytest.approx(0.5)
    assert recall_at_k(q2_ranked, q2_rel, 500) == pytest.approx(0.5)
    assert precision_at_k(q2_ranked, q2_rel, 10) == pytest.approx(0.0)

    summary = compute_retrieval_metrics(
        ranked_by_topic={"q1": q1_ranked, "q2": q2_ranked},
        qrels_by_topic={
            "q1": {"D1": 2, "D15": 1, "D120": 2, "D2": 0},
            "q2": {"D30": 2, "D520": 2},
        },
        ks=(10, 20, 50, 100, 500),
        min_relevance=1,
    )
    assert summary["recall_at_10"] == pytest.approx(round((1.0 / 3.0 + 0.0) / 2.0, 4))
    assert summary["recall_at_20"] == pytest.approx(round((2.0 / 3.0 + 0.0) / 2.0, 4))
    assert summary["recall_at_50"] == pytest.approx(round((2.0 / 3.0 + 0.5) / 2.0, 4))
    assert summary["recall_at_100"] == pytest.approx(round((2.0 / 3.0 + 0.5) / 2.0, 4))
    assert summary["recall_at_500"] == pytest.approx(round((1.0 + 0.5) / 2.0, 4))
    assert summary["precision_at_10"] == pytest.approx(0.05)
    assert summary["evaluated_queries"] == 2
    assert summary["ci_95"]["recall_at_10"][0] <= summary["recall_at_10"] <= summary["ci_95"]["recall_at_10"][1]
    assert summary["ci_95"]["recall_at_100"][0] <= summary["recall_at_100"] <= summary["ci_95"]["recall_at_100"][1]
    assert summary["ci_95"]["recall_at_500"][0] <= summary["recall_at_500"] <= summary["ci_95"]["recall_at_500"][1]
    assert summary["ci_95"]["precision_at_10"][0] <= summary["precision_at_10"] <= summary["ci_95"]["precision_at_10"][1]


def test_reciprocal_rank_and_mrr_hand_computed():
    assert reciprocal_rank(["A", "B", "C"], {"A"}) == pytest.approx(1.0)
    assert reciprocal_rank(["X", "Y", "Z", "B"], {"B"}) == pytest.approx(0.25)
    assert reciprocal_rank(["X", "Y"], {"Z"}) == pytest.approx(0.0)

    summary = compute_retrieval_metrics(
        ranked_by_topic={
            "qa": ["A", "B", "C"],
            "qb": ["X", "Y", "Z", "B"],
            "qc": ["X", "Y"],
        },
        qrels_by_topic={
            "qa": {"A": 2},
            "qb": {"B": 2},
            "qc": {"Z": 2},
        },
        min_relevance=2,
    )
    assert summary["mrr"] == pytest.approx(round((1.0 + 0.25 + 0.0) / 3.0, 4))
    assert summary["ci_95"]["mrr"][0] <= summary["mrr"] <= summary["ci_95"]["mrr"][1]


def test_graded_ndcg_at_10_hand_computed_trec_eval_formula():
    grades = {"A": 2, "B": 1, "C": 0}
    expected_dcg = 1.0 / math.log2(2) + 2.0 / math.log2(3)
    expected_idcg = 2.0 / math.log2(2) + 1.0 / math.log2(3)
    expected_ndcg = expected_dcg / expected_idcg

    assert ndcg_at_k(["B", "A", "C"], grades, k=10) == pytest.approx(expected_ndcg, rel=1e-9)
    assert ndcg_at_k(["A", "B", "C"], grades, k=10) == pytest.approx(1.0, rel=1e-9)
    assert ndcg_at_k(["C"], grades, k=10) == pytest.approx(0.0)


def test_metrics_parity_against_ir_measures_and_pytrec_eval_on_fixture():
    dataset = load_benchmark("tiny_fixture")
    qrels_by_topic = dataset.qrels_by_topic()
    min_rel = dataset.spec.retrieval_min_relevance

    ranked_by_topic = {
        "1": ["NCT00000002", "NCT00000003", "NCT00000001", "NCT00000004", "NCT00000005", "NCT00000006"],
        "2": ["NCT00000004", "NCT00000003", "NCT00000001", "NCT00000002", "NCT00000005", "NCT00000006"],
        "3": ["NCT00000006", "NCT00000002", "NCT00000001", "NCT00000005", "NCT00000003", "NCT00000004"],
    }

    ours = compute_retrieval_metrics(
        ranked_by_topic=ranked_by_topic,
        qrels_by_topic=qrels_by_topic,
        ks=(10, 20, 50, 100, 500),
        min_relevance=min_rel,
    )

    run_scores = {
        tid: {doc_id: float(len(docs) - idx) for idx, doc_id in enumerate(docs)}
        for tid, docs in ranked_by_topic.items()
    }
    ir_res = ir_measures.calc_aggregate(
        [
            ir_measures.nDCG @ 10,
            ir_measures.P(rel=min_rel) @ 10,
            ir_measures.R(rel=min_rel) @ 10,
            ir_measures.R(rel=min_rel) @ 20,
            ir_measures.R(rel=min_rel) @ 50,
            ir_measures.R(rel=min_rel) @ 100,
            ir_measures.R(rel=min_rel) @ 500,
            ir_measures.RR(rel=min_rel),
        ],
        qrels_by_topic,
        run_scores,
    )

    assert ours["ndcg_at_10"] == pytest.approx(round(ir_res[ir_measures.nDCG @ 10], 4), abs=1e-4)
    assert ours["precision_at_10"] == pytest.approx(round(ir_res[ir_measures.P(rel=min_rel) @ 10], 4), abs=1e-4)
    assert ours["recall_at_10"] == pytest.approx(round(ir_res[ir_measures.R(rel=min_rel) @ 10], 4), abs=1e-4)
    assert ours["recall_at_20"] == pytest.approx(round(ir_res[ir_measures.R(rel=min_rel) @ 20], 4), abs=1e-4)
    assert ours["recall_at_50"] == pytest.approx(round(ir_res[ir_measures.R(rel=min_rel) @ 50], 4), abs=1e-4)
    assert ours["recall_at_100"] == pytest.approx(round(ir_res[ir_measures.R(rel=min_rel) @ 100], 4), abs=1e-4)
    assert ours["recall_at_500"] == pytest.approx(round(ir_res[ir_measures.R(rel=min_rel) @ 500], 4), abs=1e-4)
    assert ours["mrr"] == pytest.approx(round(ir_res[ir_measures.RR(rel=min_rel)], 4), abs=1e-4)

    evaluator = pytrec_eval.RelevanceEvaluator(
        qrels_by_topic,
        {"ndcg_cut_10", "P_10", "recall_10"},
        relevance_level=min_rel,
    )
    pytrec_res = evaluator.evaluate(run_scores)
    pytrec_ndcg10 = sum(v["ndcg_cut_10"] for v in pytrec_res.values()) / len(pytrec_res)
    pytrec_p10 = sum(v["P_10"] for v in pytrec_res.values()) / len(pytrec_res)
    pytrec_r10 = sum(v["recall_10"] for v in pytrec_res.values()) / len(pytrec_res)
    assert ours["ndcg_at_10"] == pytest.approx(round(pytrec_ndcg10, 4), abs=1e-4)
    assert ours["precision_at_10"] == pytest.approx(round(pytrec_p10, 4), abs=1e-4)
    assert ours["recall_at_10"] == pytest.approx(round(pytrec_r10, 4), abs=1e-4)


def test_metrics_parity_against_ir_measures_deep_cutoffs():
    ranked_550 = [f"D{i}" for i in range(1, 551)]
    qrels = {
        "t1": {"D2": 2, "D10": 1, "D95": 2, "D150": 2, "D499": 2, "D530": 2},
        "t2": {"D1": 2, "D5": 2, "D101": 2, "D250": 1, "D501": 2},
    }
    ranked_by_topic = {"t1": ranked_550, "t2": list(reversed(ranked_550))}
    min_rel = 2  # TREC CT parity check

    ours = compute_retrieval_metrics(
        ranked_by_topic=ranked_by_topic,
        qrels_by_topic=qrels,
        ks=(10, 20, 50, 100, 500),
        min_relevance=min_rel,
    )
    run_scores = {
        tid: {doc_id: float(len(docs) - idx) for idx, doc_id in enumerate(docs)}
        for tid, docs in ranked_by_topic.items()
    }
    ir_res = ir_measures.calc_aggregate(
        [
            ir_measures.nDCG @ 10,
            ir_measures.P(rel=min_rel) @ 10,
            ir_measures.R(rel=min_rel) @ 100,
            ir_measures.R(rel=min_rel) @ 500,
        ],
        qrels,
        run_scores,
    )
    assert ours["ndcg_at_10"] == pytest.approx(round(ir_res[ir_measures.nDCG @ 10], 4), abs=1e-4)
    assert ours["precision_at_10"] == pytest.approx(round(ir_res[ir_measures.P(rel=min_rel) @ 10], 4), abs=1e-4)
    assert ours["recall_at_100"] == pytest.approx(round(ir_res[ir_measures.R(rel=min_rel) @ 100], 4), abs=1e-4)
    assert ours["recall_at_500"] == pytest.approx(round(ir_res[ir_measures.R(rel=min_rel) @ 500], 4), abs=1e-4)


def test_bootstrap_ci_bounds():
    assert bootstrap_ci_95([]) == [0.0, 0.0]
    assert bootstrap_ci_95([0.5]) == [0.5, 0.5]
    lo, hi = bootstrap_ci_95([0.0, 0.5, 1.0, 0.5, 1.0], n_resamples=500, seed=42)
    assert 0.0 <= lo <= 0.6 <= hi <= 1.0


def test_verdict_metrics_per_dataset_trec_binary_with_abstention_and_sigir_3class():
    # TREC CT 2021/2022: 2=Eligible, 1=Not Eligible (Excluded), 0=Not Eligible
    for name in ("trec_ct_2021", "trec_ct_2022", "tiny_fixture"):
        spec = get_dataset_spec(name)
        assert spec.retrieval_min_relevance == 2
        assert relevance_to_verdict(2, name) == "Eligible"
        assert relevance_to_verdict(1, name) == "Not Eligible"
        assert relevance_to_verdict(0, name) == "Not Eligible"

        # 4 judged pairs: 1 Eligible->Eligible, 1 Eligible->Possibly Eligible (abstention),
        # 1 Not Eligible->Not Eligible, 1 Not Eligible->Eligible (FP)
        res = compute_verdict_metrics(
            y_true=["Eligible", "Eligible", "Not Eligible", "Not Eligible"],
            y_pred=["Eligible", "Possibly Eligible", "Not Eligible", "Eligible"],
            dataset_spec=spec,
        )
        assert res["skipped"] is False
        assert res["mode"] == "binary_with_abstention"
        assert res["total"] == 4
        assert res["decided_count"] == 3
        assert res["abstention_count"] == 1
        assert res["abstention_rate"] == pytest.approx(0.25)
        assert res["abstention_breakdown"] == {"on_eligible": 1, "on_not_eligible": 0}
        assert res["accuracy"] == pytest.approx(round(2.0 / 3.0, 4))
        assert res["overall_exact_accuracy"] == pytest.approx(0.5)
        assert res["confusion_matrix_row_labels"] == ["Eligible", "Not Eligible"]
        assert res["confusion_matrix_col_labels"] == list(VERDICT_LABELS)
        assert res["confusion_matrix"] == [
            [1, 1, 0],
            [1, 0, 1],
        ]

    # SIGIR 2016: 0=Not Eligible, 1=Possibly Eligible, 2=Eligible -> 3-class evaluation
    sigir_spec = get_dataset_spec("sigir_2016")
    assert sigir_spec.retrieval_min_relevance == 1
    assert relevance_to_verdict(2, "sigir_2016") == "Eligible"
    assert relevance_to_verdict(1, "sigir_2016") == "Possibly Eligible"
    assert relevance_to_verdict(0, "sigir_2016") == "Not Eligible"

    y_true = [
        "Eligible",
        "Eligible",
        "Possibly Eligible",
        "Possibly Eligible",
        "Not Eligible",
        "Not Eligible",
    ]
    y_pred = [
        "Eligible",
        "Possibly Eligible",
        "Possibly Eligible",
        "Not Eligible",
        "Not Eligible",
        "Not Eligible",
    ]

    sigir_res = compute_verdict_metrics(y_true, y_pred, dataset_spec=sigir_spec)
    assert sigir_res["skipped"] is False
    assert sigir_res["mode"] == "three_class"
    assert sigir_res["labels"] == list(VERDICT_LABELS)
    assert sigir_res["accuracy"] == pytest.approx(round(4.0 / 6.0, 4))
    assert sigir_res["macro_f1"] == pytest.approx(round(((2.0 / 3.0) + 0.5 + 0.8) / 3.0, 4))
    assert sigir_res["confusion_matrix"] == [
        [1, 1, 0],
        [0, 1, 1],
        [0, 0, 2],
    ]

    cis = bootstrap_verdict_cis(y_true, y_pred, dataset_spec=sigir_spec, n_resamples=200, seed=42)
    assert cis["accuracy"][0] <= sigir_res["accuracy"] <= cis["accuracy"][1]
    assert cis["macro_f1"][0] <= sigir_res["macro_f1"] <= cis["macro_f1"][1]
    for lbl in VERDICT_LABELS:
        lo, hi = cis["per_class_recall"][lbl]
        assert 0.0 <= lo <= sigir_res["per_class"][lbl]["recall"] <= hi <= 1.0


def test_paired_bootstrap_ndcg10_and_per_topic_eligible_counts():
    # Significant difference across 10 topics (config A strictly outperforms B on every topic)
    scores_a = {f"t{i}": {"ndcg_at_10": 0.45 + 0.01 * (i % 3)} for i in range(10)}
    scores_b = {f"t{i}": {"ndcg_at_10": 0.20 + 0.01 * (i % 3)} for i in range(10)}
    sig = paired_bootstrap_ndcg10(
        scores_a,
        scores_b,
        config_a="dense_medcpt",
        config_b="bm25",
        n_resamples=500,
        seed=42,
    )
    assert sig["num_topics"] == 10
    assert sig["mean_diff"] == pytest.approx(0.25)
    assert sig["ci_95"] == [0.25, 0.25]
    assert sig["ci_excludes_zero"] is True
    assert sig["p_value"] < 0.05
    assert len(sig["per_topic_diff"]) == 10

    # Zero-difference / overlapping check includes zero in CI
    tied = paired_bootstrap_ndcg10(scores_a, scores_a, n_resamples=200, seed=42)
    assert tied["mean_diff"] == 0.0
    assert tied["ci_95"] == [0.0, 0.0]
    assert tied["ci_excludes_zero"] is False
    assert tied["p_value"] == pytest.approx(1.0)

    # Check per_topic breakdown exposes eligible_count (grade >= min_relevance) and recall_at_100
    summary = compute_retrieval_metrics(
        ranked_by_topic={"t1": ["D1", "D2", "D3"]},
        qrels_by_topic={"t1": {"D1": 2, "D2": 1, "D3": 2, "D99": 2}},
        ks=(10, 100, 500),
        min_relevance=2,
    )
    assert summary["per_topic"]["t1"]["eligible_count"] == 3
    assert summary["per_topic"]["t1"]["recall_at_100"] == pytest.approx(round(2.0 / 3.0, 4))
