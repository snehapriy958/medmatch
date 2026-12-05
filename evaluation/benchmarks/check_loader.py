"""Loader smoke-check script for validating real TREC CT 2021/2022 and SIGIR 2016 directories."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from evaluation.benchmarks.loaders import load_benchmark
from evaluation.benchmarks.models import relevance_to_verdict


def inspect_dataset(dataset_name: str, data_dir: str | Path | None = None) -> dict[str, Any]:
    """Load dataset, validate structural integrity loudly, and summarize counts & label distribution."""
    dataset = load_benchmark(dataset_name, data_dir=data_dir)
    if not dataset.topics:
        raise ValueError(f"Dataset '{dataset.name}' loaded 0 topics.")
    if not dataset.trials:
        raise ValueError(f"Dataset '{dataset.name}' loaded 0 trials.")
    if not dataset.qrels:
        raise ValueError(f"Dataset '{dataset.name}' loaded 0 qrels.")

    topic_ids = {t.topic_id for t in dataset.topics}
    matched_topics = {q.topic_id for q in dataset.qrels if q.topic_id in topic_ids}
    matched_trials = {q.trial_id for q in dataset.qrels if q.trial_id in dataset.trials}
    missing_qrel_trials = {q.trial_id for q in dataset.qrels if q.trial_id not in dataset.trials}

    if not matched_topics:
        raise ValueError(
            f"Dataset '{dataset.name}' has 0 qrels matching loaded topic IDs."
        )
    if not matched_trials:
        raise ValueError(
            f"Dataset '{dataset.name}' has 0 qrels matching loaded trial IDs in corpus."
        )

    grade_counts = Counter(q.relevance for q in dataset.qrels)
    verdict_counts = Counter(
        relevance_to_verdict(q.relevance, dataset_name=dataset.name)
        for q in dataset.qrels
    )

    return {
        "dataset": dataset.name,
        "citation": dataset.spec.citation if dataset.spec else "",
        "topics_count": len(dataset.topics),
        "trials_count": len(dataset.trials),
        "qrels_count": len(dataset.qrels),
        "topics_with_qrels": len(matched_topics),
        "judged_trials_in_corpus": len(matched_trials),
        "missing_qrel_trials": len(missing_qrel_trials),
        "qrel_grade_distribution": {str(k): grade_counts[k] for k in sorted(grade_counts)},
        "verdict_label_distribution": dict(sorted(verdict_counts.items())),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Smoke-check a local benchmark directory and fail loudly on malformed data."
    )
    parser.add_argument(
        "--dataset",
        required=True,
        choices=["trec_ct_2021", "trec_ct_2022", "sigir_2016", "tiny_fixture"],
        help="Benchmark dataset format to validate.",
    )
    parser.add_argument(
        "--data-dir",
        default=None,
        help="Path to the local benchmark directory (overrides MEDMATCH_EVAL_DATA_DIR).",
    )
    args = parser.parse_args(argv)

    summary = inspect_dataset(args.dataset, data_dir=args.data_dir)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
