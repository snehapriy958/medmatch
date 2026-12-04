"""Export TREC Clinical Trials 2021/2022 from ir_datasets into MedMatch loader layout."""

from __future__ import annotations

import argparse
import json
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any
from urllib.request import urlopen

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

TREC_2022_QRELS_URL = "https://trec.nist.gov/data/trials/qrels2022.txt"

DATASET_MAP = {
    "trec_ct_2021": {
        "ir_id": "clinicaltrials/2021/trec-ct-2021",
        "topics_filename": "topics2021.xml",
        "qrels_filename": "qrels2021.txt",
        "fallback_qrels_url": None,
    },
    "trec_ct_2022": {
        "ir_id": "clinicaltrials/2021/trec-ct-2022",
        "topics_filename": "topics2022.xml",
        "qrels_filename": "qrels2022.txt",
        "fallback_qrels_url": TREC_2022_QRELS_URL,
    },
}


def _ensure_ir_datasets_home() -> None:
    if not os.getenv("IR_DATASETS_HOME"):
        default_home = REPO_ROOT / "evaluation" / ".cache" / "ir_datasets"
        default_home.mkdir(parents=True, exist_ok=True)
        os.environ["IR_DATASETS_HOME"] = str(default_home)


def export_dataset(
    dataset_name: str,
    output_dir: str | Path | None = None,
    include_corpus: bool = False,
    fetch_missing_qrels: bool = True,
) -> dict[str, Any]:
    """Export topics, qrels (and optionally corpus.jsonl) into evaluation/data/<dataset_name>/."""
    if dataset_name not in DATASET_MAP:
        raise ValueError(f"Unsupported dataset '{dataset_name}'. Choose from: {sorted(DATASET_MAP)}")

    _ensure_ir_datasets_home()
    import ir_datasets

    cfg = DATASET_MAP[dataset_name]
    out_root = Path(output_dir) if output_dir else REPO_ROOT / "evaluation" / "data" / dataset_name
    out_root.mkdir(parents=True, exist_ok=True)

    ds = ir_datasets.load(cfg["ir_id"])

    # 1. Export topics XML (<topics><topic number="...">...</topic></topics>)
    topics_root = ET.Element("topics")
    topics_count = 0
    for q in ds.queries_iter():
        elem = ET.SubElement(topics_root, "topic", {"number": str(q.query_id)})
        elem.text = str(getattr(q, "text", "") or getattr(q, "description", "")).strip()
        topics_count += 1

    topics_path = out_root / cfg["topics_filename"]
    ET.ElementTree(topics_root).write(topics_path, encoding="utf-8", xml_declaration=True)

    # 2. Export qrels (4-column TREC format: topic_id 0 nct_id relevance)
    qrels_path = out_root / cfg["qrels_filename"]
    qrels_count = 0
    qrels_warning = None
    if ds.has_qrels():
        with open(qrels_path, "w", encoding="utf-8") as f:
            for qrel in ds.qrels_iter():
                f.write(f"{qrel.query_id} 0 {qrel.doc_id} {qrel.relevance}\n")
                qrels_count += 1
    elif fetch_missing_qrels and cfg["fallback_qrels_url"]:
        try:
            with urlopen(cfg["fallback_qrels_url"], timeout=30) as resp:
                raw_qrels = resp.read().decode("utf-8")
            qrels_path.write_text(raw_qrels, encoding="utf-8")
            qrels_count = sum(1 for line in raw_qrels.splitlines() if line.strip())
        except Exception as exc:
            qrels_warning = (
                f"ir_datasets has no qrels for '{cfg['ir_id']}' and fetching "
                f"{cfg['fallback_qrels_url']} failed ({exc}). Download manually to {qrels_path}."
            )

    # 3. Optionally export corpus.jsonl (NOT downloaded unless include_corpus=True)
    corpus_count = 0
    corpus_path = None
    if include_corpus:
        corpus_path = out_root / "corpus.jsonl"
        with open(corpus_path, "w", encoding="utf-8") as f:
            for doc in ds.docs_iter():
                rec = {
                    "nct_id": doc.doc_id,
                    "title": doc.title,
                    "condition": doc.condition,
                    "brief_summary": doc.summary,
                    "eligibility_text": doc.eligibility,
                }
                f.write(json.dumps(rec) + "\n")
                corpus_count += 1

    return {
        "dataset": dataset_name,
        "ir_datasets_id": cfg["ir_id"],
        "output_dir": str(out_root),
        "topics_file": str(topics_path),
        "topics_exported": topics_count,
        "qrels_file": str(qrels_path) if qrels_path.exists() else None,
        "qrels_exported": qrels_count,
        "qrels_warning": qrels_warning,
        "corpus_exported": corpus_count,
        "corpus_file": str(corpus_path) if corpus_path else None,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Export TREC Clinical Trials 2021/2022 from ir_datasets to loader directory."
    )
    parser.add_argument(
        "--dataset",
        required=True,
        choices=sorted(DATASET_MAP.keys()),
        help="Dataset to export.",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Target directory (default: evaluation/data/<dataset>).",
    )
    parser.add_argument(
        "--include-corpus",
        action="store_true",
        help="Also download and export the full ~375k trial corpus (~1.67 GiB download).",
    )
    parser.add_argument(
        "--no-fallback-qrels",
        action="store_true",
        help="Do not download qrels2022.txt from trec.nist.gov when ir_datasets lacks 2022 qrels.",
    )
    args = parser.parse_args(argv)

    summary = export_dataset(
        dataset_name=args.dataset,
        output_dir=args.output_dir,
        include_corpus=args.include_corpus,
        fetch_missing_qrels=not args.no_fallback_qrels,
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
