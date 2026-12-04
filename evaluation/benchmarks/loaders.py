"""Loaders for TREC Clinical Trials 2021/2022 and SIGIR 2016 benchmarks.

All loaders read from a configurable local directory path (or MEDMATCH_EVAL_DATA_DIR)
and support standard XML/qrel distributions as well as JSON/JSONL trial corpora.
"""

from __future__ import annotations

import json
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path
import random
from typing import Iterable

from evaluation.benchmarks.models import (
    BenchmarkDataset,
    BenchmarkQrel,
    BenchmarkTopic,
    BenchmarkTrial,
    get_dataset_spec,
)

DEFAULT_EVAL_DATA_ENV = "MEDMATCH_EVAL_DATA_DIR"

_INCLUSION_HEADER_RE = re.compile(
    r"(?:^|\n)\s*inclusion\s+criteria\s*:?\s*(?:\n|$)", re.IGNORECASE
)
_EXCLUSION_HEADER_RE = re.compile(
    r"(?:^|\n)\s*exclusion\s+criteria\s*:?\s*(?:\n|$)", re.IGNORECASE
)


def _normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _parse_criteria_sections(eligibility_text: str) -> tuple[list[str], list[str]]:
    """Split ClinicalTrials.gov eligibility textblock into inclusion & exclusion lists."""
    if not eligibility_text or not eligibility_text.strip():
        return [], []

    inc_match = _INCLUSION_HEADER_RE.search(eligibility_text)
    exc_match = _EXCLUSION_HEADER_RE.search(eligibility_text)

    inc_block = ""
    exc_block = ""

    if inc_match and exc_match:
        if inc_match.start() < exc_match.start():
            inc_block = eligibility_text[inc_match.end() : exc_match.start()]
            exc_block = eligibility_text[exc_match.end() :]
        else:
            exc_block = eligibility_text[exc_match.end() : inc_match.start()]
            inc_block = eligibility_text[inc_match.end() :]
    elif inc_match:
        inc_block = eligibility_text[inc_match.end() :]
    elif exc_match:
        exc_block = eligibility_text[exc_match.end() :]
    else:
        inc_block = eligibility_text

    def _split_lines(block: str) -> list[str]:
        items: list[str] = []
        for raw_line in block.splitlines():
            cleaned = re.sub(r"^\s*(?:[-*]|\d+[.)])\s*", "", raw_line).strip()
            if cleaned:
                items.append(cleaned)
        return items

    return _split_lines(inc_block), _split_lines(exc_block)


def _find_first_existing(base_dir: Path, candidates: Iterable[str]) -> Path | None:
    for rel in candidates:
        candidate = base_dir / rel
        if candidate.exists():
            return candidate
    return None


def resolve_benchmark_dir(name: str, data_dir: str | Path | None = None) -> Path:
    """Resolve the local directory for a named benchmark."""
    if data_dir is not None:
        resolved = Path(data_dir)
    else:
        env_root = os.getenv(DEFAULT_EVAL_DATA_ENV)
        if env_root:
            resolved = Path(env_root) / name
        else:
            repo_root = Path(__file__).resolve().parents[2]
            resolved = repo_root / "evaluation" / "data" / name

    if not resolved.exists():
        raise FileNotFoundError(
            f"Benchmark directory for '{name}' not found at '{resolved}'. "
            f"Pass --data-dir or set {DEFAULT_EVAL_DATA_ENV}. "
            "See evaluation/README.md for download and directory layout instructions."
        )
    return resolved


def load_trec_ct_topics(topics_path: str | Path) -> list[BenchmarkTopic]:
    """Load TREC Clinical Trials 2021/2022 XML topics.

    Supports both:
    - Direct text in `<topic number="1">...</topic>` (TREC CT 2021/2022 format)
    - Nested sub-elements like `<summary>`, `<description>`, `<title>`
    - JSONL (`{"topic_id": ..., "text": ...}`) or TSV (`topic_id\\ttext`)
    """
    path = Path(topics_path)
    if not path.exists():
        raise FileNotFoundError(f"Topics file not found: {path}")

    suffix = path.suffix.lower()
    if suffix == ".jsonl":
        topics: list[BenchmarkTopic] = []
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                tid = str(obj.get("topic_id") or obj.get("id") or obj.get("number"))
                text = _normalize_whitespace(
                    str(obj.get("text") or obj.get("description") or obj.get("summary") or "")
                )
                if tid and text:
                    topics.append(BenchmarkTopic(topic_id=tid, text=text, metadata=obj))
        return topics

    if suffix in {".tsv", ".txt"}:
        topics = []
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = line.split("\t", 1)
                if len(parts) == 2:
                    topics.append(
                        BenchmarkTopic(topic_id=parts[0].strip(), text=_normalize_whitespace(parts[1]))
                    )
        return topics

    tree = ET.parse(path)
    root = tree.getroot()
    topics = []

    for idx, elem in enumerate(root.findall(".//topic"), start=1):
        topic_id = (
            elem.attrib.get("number")
            or elem.attrib.get("id")
            or _child_text(elem, ["number", "num", "NUM", "id"])
            or str(idx)
        ).strip()

        # Prefer structured fields if present, otherwise capture all inner text
        sub_parts = [
            _child_text(elem, [tag])
            for tag in ("title", "TITLE", "summary", "SUMMARY", "description", "DESC", "text")
        ]
        non_empty_parts = [p for p in sub_parts if p]
        if non_empty_parts:
            text = _normalize_whitespace(" ".join(non_empty_parts))
        else:
            text = _normalize_whitespace(" ".join(elem.itertext()))

        if topic_id and text:
            topics.append(
                BenchmarkTopic(
                    topic_id=topic_id,
                    text=text,
                    metadata=dict(elem.attrib),
                )
            )

    if not topics:
        raise ValueError(f"No topics parsed from '{path}'.")
    return topics


def load_sigir_2016_topics(topics_path: str | Path) -> list[BenchmarkTopic]:
    """Load SIGIR 2016 patient-to-trial topics (Koopman & Zuccon 2016).

    Handles:
    - TREC CDS / SIGIR 2016 XML (`<TOP><NUM>...</NUM><TITLE>...</TITLE><DESC>...</DESC></TOP>`
      or `<topics><topic number="...">...</topic></topics>`)
    - JSONL / TSV fallback via `load_trec_ct_topics`
    """
    path = Path(topics_path)
    if not path.exists():
        raise FileNotFoundError(f"SIGIR 2016 topics file not found: {path}")

    if path.suffix.lower() in {".jsonl", ".tsv", ".txt"}:
        return load_trec_ct_topics(path)

    raw_text = path.read_text(encoding="utf-8")
    try:
        root = ET.fromstring(raw_text)
    except ET.ParseError:
        # CSIRO SIGIR 2016 .topics files use SGML-style <TOP> blocks without root wrappers or </TITLE> tags.
        if path.suffix.lower() == ".topics" and ("<TOP>" in raw_text or "<top>" in raw_text):
            topics: list[BenchmarkTopic] = []
            blocks = re.findall(r"<TOP>(.*?)</TOP>", raw_text, flags=re.IGNORECASE | re.DOTALL)
            for idx, block in enumerate(blocks, start=1):
                num_match = re.search(r"<NUM>\s*([^<\r\n]+)", block, flags=re.IGNORECASE)
                topic_id = num_match.group(1).strip() if num_match else str(idx)
                body_match = re.search(
                    r"<(?:TITLE|SUMMARY|DESC|DESCRIPTION)>\s*(.+)",
                    block,
                    flags=re.IGNORECASE | re.DOTALL,
                )
                body = _normalize_whitespace(
                    re.sub(r"</?(?:TITLE|SUMMARY|DESC|DESCRIPTION|NARR|NUM|TOP)>", " ", body_match.group(1) if body_match else block, flags=re.IGNORECASE)
                )
                if topic_id and body:
                    topics.append(
                        BenchmarkTopic(topic_id=topic_id, text=body, metadata={"format": "sigir_sgml_topics"})
                    )
            if not topics:
                raise ValueError(f"No SIGIR 2016 topics parsed from '{path}'.")
            return topics
        raise

    # Check standard <topic> format first
    if root.findall(".//topic"):
        return load_trec_ct_topics(path)

    topics: list[BenchmarkTopic] = []
    top_nodes = root.findall(".//TOP") or root.findall(".//top")
    for idx, elem in enumerate(top_nodes, start=1):
        topic_id = (_child_text(elem, ["NUM", "num", "number", "id"]) or str(idx)).strip()
        parts = [
            _child_text(elem, ["TITLE", "title"]),
            _child_text(elem, ["SUMMARY", "summary"]),
            _child_text(elem, ["DESC", "desc", "DESCRIPTION", "description"]),
            _child_text(elem, ["NARR", "narr"]),
        ]
        text = _normalize_whitespace(" ".join(p for p in parts if p))
        if topic_id and text:
            topics.append(BenchmarkTopic(topic_id=topic_id, text=text, metadata={"format": "sigir_top"}))

    if not topics:
        raise ValueError(f"No SIGIR 2016 topics parsed from '{path}'.")
    return topics


def _child_text(elem: ET.Element, tags: list[str]) -> str:
    for tag in tags:
        child = elem.find(tag)
        if child is not None:
            txt = _normalize_whitespace(" ".join(child.itertext()))
            if txt:
                return txt
    return ""


def load_qrels(
    qrels_path: str | Path,
    dataset_name: str = "trec_ct_2021",
) -> list[BenchmarkQrel]:
    """Load TREC/SIGIR 4-column qrels: `<topic_id> <iteration> <nct_id> <relevance>`."""
    path = Path(qrels_path)
    if not path.exists():
        raise FileNotFoundError(f"Qrels file not found: {path}")

    qrels: list[BenchmarkQrel] = []
    with open(path, "r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, start=1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            parts = stripped.split()
            if len(parts) < 4:
                raise ValueError(
                    f"Malformed qrels line {line_num} in '{path}': expected 4 columns, got {len(parts)}."
                )
            topic_id = parts[0].strip()
            trial_id = parts[2].strip()
            relevance = int(parts[3].strip())
            qrels.append(
                BenchmarkQrel(
                    topic_id=topic_id,
                    trial_id=trial_id,
                    relevance=relevance,
                    dataset_name=dataset_name,
                )
            )

    if not qrels:
        raise ValueError(f"No qrels parsed from '{path}'.")
    return qrels


def _parse_clinical_study_xml_root(root: ET.Element, fallback_id: str) -> BenchmarkTrial | None:
    study = root if root.tag == "clinical_study" else root.find(".//clinical_study")
    if study is None:
        return None

    trial_id = _child_text(study, ["id_info/nct_id", "nct_id"]) or fallback_id
    brief_title = _child_text(study, ["brief_title"])
    official_title = _child_text(study, ["official_title"])
    title = brief_title or official_title or trial_id

    conditions = [
        _normalize_whitespace(" ".join(c.itertext()))
        for c in study.findall("condition")
    ]
    condition = "; ".join(c for c in conditions if c)

    phase = _child_text(study, ["phase"])
    status = _child_text(study, ["overall_status"])
    brief_summary = _child_text(study, ["brief_summary/textblock", "brief_summary"])

    elig_elem = study.find("eligibility")
    eligibility_text = ""
    minimum_age = ""
    maximum_age = ""
    gender = ""
    if elig_elem is not None:
        criteria_tb = elig_elem.find("criteria/textblock")
        if criteria_tb is not None:
            eligibility_text = "".join(criteria_tb.itertext()).strip()
        else:
            eligibility_text = _child_text(elig_elem, ["criteria"])
        minimum_age = _child_text(elig_elem, ["minimum_age"])
        maximum_age = _child_text(elig_elem, ["maximum_age"])
        gender = _child_text(elig_elem, ["gender", "sex"])

    inc, exc = _parse_criteria_sections(eligibility_text)
    return BenchmarkTrial(
        trial_id=trial_id,
        title=title,
        condition=condition,
        phase=phase,
        status=status,
        brief_summary=brief_summary,
        eligibility_text=_normalize_whitespace(eligibility_text),
        inclusion_criteria=inc,
        exclusion_criteria=exc,
        minimum_age=minimum_age,
        maximum_age=maximum_age,
        gender=gender,
    )


def _parse_clinical_study_xml(xml_path: Path) -> BenchmarkTrial | None:
    tree = ET.parse(xml_path)
    return _parse_clinical_study_xml_root(tree.getroot(), fallback_id=xml_path.stem)


def _trial_from_dict(obj: dict) -> BenchmarkTrial:
    trial_id = str(obj.get("trial_id") or obj.get("nct_id") or obj.get("_id") or obj.get("id"))
    title = _normalize_whitespace(str(obj.get("title") or obj.get("brief_title") or trial_id))
    eligibility_text = str(obj.get("eligibility_text") or obj.get("text") or "")
    inc = list(obj.get("inclusion_criteria") or [])
    exc = list(obj.get("exclusion_criteria") or [])
    if not inc and not exc and eligibility_text:
        inc, exc = _parse_criteria_sections(eligibility_text)

    return BenchmarkTrial(
        trial_id=trial_id,
        title=title,
        condition=_normalize_whitespace(str(obj.get("condition") or "")),
        phase=_normalize_whitespace(str(obj.get("phase") or "")),
        status=_normalize_whitespace(str(obj.get("status") or obj.get("overall_status") or "")),
        brief_summary=_normalize_whitespace(str(obj.get("brief_summary") or "")),
        eligibility_text=_normalize_whitespace(eligibility_text),
        inclusion_criteria=inc,
        exclusion_criteria=exc,
        minimum_age=str(obj.get("minimum_age") or ""),
        maximum_age=str(obj.get("maximum_age") or ""),
        gender=str(obj.get("gender") or ""),
    )


def load_clinical_trials_corpus(corpus_path: str | Path) -> dict[str, BenchmarkTrial]:
    """Load a clinical trial corpus from XML files directory or JSON/JSONL file."""
    path = Path(corpus_path)
    if not path.exists():
        raise FileNotFoundError(f"Trial corpus path not found: {path}")

    trials: dict[str, BenchmarkTrial] = {}

    if path.is_file():
        suffix = path.suffix.lower()
        if suffix == ".jsonl":
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    trial = _trial_from_dict(json.loads(line))
                    trials[trial.trial_id] = trial
        elif suffix == ".json":
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            records = data if isinstance(data, list) else data.get("trials", [])
            for item in records:
                trial = _trial_from_dict(item)
                trials[trial.trial_id] = trial
        elif suffix == ".xml":
            parsed = _parse_clinical_study_xml(path)
            if parsed is not None:
                trials[parsed.trial_id] = parsed
        else:
            raise ValueError(f"Unsupported corpus file format: {path}")
    else:
        for xml_file in sorted(path.rglob("*.xml")):
            if xml_file.name.startswith("._"):
                continue
            parsed = _parse_clinical_study_xml(xml_file)
            if parsed is not None:
                trials[parsed.trial_id] = parsed

        if not trials:
            # Check for JSONL/JSON inside directory
            for jsonl_file in sorted(path.glob("*.jsonl")):
                trials.update(load_clinical_trials_corpus(jsonl_file))

    if not trials:
        raise ValueError(f"No clinical trials loaded from '{path}'.")
    return trials


def _load_trec_ct_release(
    name: str,
    data_dir: str | Path | None,
    topic_candidates: list[str],
    qrel_candidates: list[str],
    corpus_candidates: list[str],
) -> BenchmarkDataset:
    root = resolve_benchmark_dir(name, data_dir)

    topics_file = _find_first_existing(root, topic_candidates)
    if topics_file is None:
        raise FileNotFoundError(
            f"Topics file not found in '{root}'. Expected one of: {topic_candidates}"
        )

    qrels_file = _find_first_existing(root, qrel_candidates)
    if qrels_file is None:
        raise FileNotFoundError(
            f"Qrels file not found in '{root}'. Expected one of: {qrel_candidates}"
        )

    corpus_path = _find_first_existing(root, corpus_candidates)
    if corpus_path is None:
        raise FileNotFoundError(
            f"Trial corpus not found in '{root}'. Expected one of: {corpus_candidates}"
        )

    return BenchmarkDataset(
        name=name,
        topics=load_trec_ct_topics(topics_file),
        trials=load_clinical_trials_corpus(corpus_path),
        qrels=load_qrels(qrels_file, dataset_name=name),
        spec=get_dataset_spec(name),
    )


def load_trec_ct_2021(data_dir: str | Path | None = None) -> BenchmarkDataset:
    """Load TREC Clinical Trials 2021 benchmark from a local directory."""
    return _load_trec_ct_release(
        name="trec_ct_2021",
        data_dir=data_dir,
        topic_candidates=["topics2021.xml", "topics.xml", "topics.jsonl"],
        qrel_candidates=["qrels2021.txt", "qrels-clinical_trials2021.txt", "qrels.txt"],
        corpus_candidates=["corpus", "trials", "ClinicalTrials.2021-04-27.trials", "corpus.jsonl"],
    )


def load_trec_ct_2022(data_dir: str | Path | None = None) -> BenchmarkDataset:
    """Load TREC Clinical Trials 2022 benchmark from a local directory."""
    return _load_trec_ct_release(
        name="trec_ct_2022",
        data_dir=data_dir,
        topic_candidates=["topics2022.xml", "topics.xml", "topics.jsonl"],
        qrel_candidates=["qrels2022.txt", "qrels-clinical_trials2022.txt", "qrels.txt"],
        corpus_candidates=["corpus", "trials", "ClinicalTrials.2022.trials", "corpus.jsonl"],
    )


def load_sigir_2016(data_dir: str | Path | None = None) -> BenchmarkDataset:
    """Load SIGIR 2016 patient-to-trial benchmark (Koopman & Zuccon 2016)."""
    root = resolve_benchmark_dir("sigir_2016", data_dir)

    topic_candidates = [
        "topics-2014_2015-description.xml",
        "topics-2014_2015-description.topics",
        "topics-2014_2015-summary.xml",
        "topics-2014_2015-summary.topics",
        "topics.xml",
        "topics.jsonl",
    ]
    qrel_candidates = [
        "qrels-clinical_trials.txt",
        "adjudicated-qrels.txt",
        "qrels.txt",
    ]
    corpus_candidates = ["corpus", "trials", "clinicaltrials", "corpus.jsonl"]

    topics_file = _find_first_existing(root, topic_candidates)
    if topics_file is None:
        raise FileNotFoundError(
            f"SIGIR 2016 topics file not found in '{root}'. Expected one of: {topic_candidates}"
        )

    qrels_file = _find_first_existing(root, qrel_candidates)
    if qrels_file is None:
        raise FileNotFoundError(
            f"SIGIR 2016 qrels file not found in '{root}'. Expected one of: {qrel_candidates}"
        )

    corpus_path = _find_first_existing(root, corpus_candidates)
    if corpus_path is None:
        raise FileNotFoundError(
            f"SIGIR 2016 trial corpus not found in '{root}'. Expected one of: {corpus_candidates}"
        )

    return BenchmarkDataset(
        name="sigir_2016",
        topics=load_sigir_2016_topics(topics_file),
        trials=load_clinical_trials_corpus(corpus_path),
        qrels=load_qrels(qrels_file, dataset_name="sigir_2016"),
        spec=get_dataset_spec("sigir_2016"),
    )


def get_or_create_split(
    dataset: BenchmarkDataset,
    split_path: str | Path | None = None,
    dev_ratio: float = 0.4,
    seed: int = 42,
) -> tuple[list[BenchmarkTopic], list[BenchmarkTopic], dict[str, object]]:
    """Return fixed seeded dev/test topic splits, persisting to a JSON split file."""
    if not (0.0 < dev_ratio < 1.0):
        raise ValueError(f"dev_ratio must be in (0, 1), got {dev_ratio}.")

    resolved_path = (
        Path(split_path)
        if split_path is not None
        else Path(__file__).resolve().parents[1]
        / "splits"
        / f"{dataset.name}_split_seed{seed}.json"
    )
    topic_by_id = {t.topic_id: t for t in dataset.topics}

    if resolved_path.exists():
        saved = json.loads(resolved_path.read_text(encoding="utf-8"))
        dev_ids = [tid for tid in saved["dev_topic_ids"] if tid in topic_by_id]
        test_ids = [tid for tid in saved["test_topic_ids"] if tid in topic_by_id]
    else:
        all_ids = sorted(topic_by_id.keys())
        if len(all_ids) < 2:
            raise ValueError(
                f"Need at least 2 topics to build a dev/test split, found {len(all_ids)}."
            )
        shuffled = list(all_ids)
        random.Random(seed).shuffle(shuffled)
        dev_count = max(1, min(len(shuffled) - 1, round(len(shuffled) * dev_ratio)))
        dev_ids = sorted(shuffled[:dev_count])
        test_ids = sorted(shuffled[dev_count:])

        resolved_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "dataset": dataset.name,
            "seed": seed,
            "dev_ratio": dev_ratio,
            "dev_topic_ids": dev_ids,
            "test_topic_ids": test_ids,
        }
        resolved_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    dev_topics = [topic_by_id[tid] for tid in dev_ids]
    test_topics = [topic_by_id[tid] for tid in test_ids]
    split_meta: dict[str, object] = {
        "split_file": str(resolved_path),
        "seed": seed,
        "dev_ratio": dev_ratio,
        "dev_topic_count": len(dev_topics),
        "test_topic_count": len(test_topics),
        "dev_topic_ids": dev_ids,
        "test_topic_ids": test_ids,
    }
    return dev_topics, test_topics, split_meta


def subset_corpus(
    dataset: BenchmarkDataset,
    max_trials: int | None,
    seed: int = 42,
) -> tuple[BenchmarkDataset, dict[str, int]]:
    """Deterministically subset trial corpus to max_trials while retaining judged trials."""
    total_size = len(dataset.trials)
    judged_ids = sorted({q.trial_id for q in dataset.qrels if q.trial_id in dataset.trials})
    judged_count = len(judged_ids)

    if max_trials is None or max_trials >= total_size:
        return dataset, {
            "corpus_size_total": total_size,
            "corpus_size_used": total_size,
            "judged_trials_count": judged_count,
        }
    if max_trials <= 0:
        raise ValueError(f"--corpus-subset must be positive, got {max_trials}.")

    print(f"[corpus-subset] Judged trials in corpus: {judged_count} (requested subset: {max_trials})")
    if max_trials < judged_count:
        import warnings

        msg = (
            f"--corpus-subset ({max_trials}) is smaller than judged_trials_count ({judged_count}); "
            f"retaining all {judged_count} judged trials so qrels remain evaluable."
        )
        warnings.warn(msg, UserWarning, stacklevel=2)
        print(f"WARNING: {msg}")
        selected_ids = judged_ids
    else:
        judged_set = set(judged_ids)
        unjudged = sorted(tid for tid in dataset.trials if tid not in judged_set)
        random.Random(seed).shuffle(unjudged)
        needed = max_trials - judged_count
        selected_ids = sorted(judged_ids + unjudged[:needed])

    sub_trials = {tid: dataset.trials[tid] for tid in selected_ids}
    sub_dataset = BenchmarkDataset(
        name=dataset.name,
        topics=dataset.topics,
        trials=sub_trials,
        qrels=dataset.qrels,
        spec=dataset.spec,
    )
    return sub_dataset, {
        "corpus_size_total": total_size,
        "corpus_size_used": len(sub_trials),
        "judged_trials_count": judged_count,
    }


def load_benchmark(name: str, data_dir: str | Path | None = None) -> BenchmarkDataset:
    """Dispatch benchmark loading by canonical dataset name."""
    normalized = name.strip().lower()
    if normalized == "trec_ct_2021":
        return load_trec_ct_2021(data_dir)
    if normalized == "trec_ct_2022":
        return load_trec_ct_2022(data_dir)
    if normalized == "sigir_2016":
        return load_sigir_2016(data_dir)
    if normalized == "tiny_fixture":
        fixture_dir = (
            Path(data_dir)
            if data_dir is not None
            else Path(__file__).resolve().parents[1] / "fixtures" / "benchmark_tiny"
        )
        return _load_trec_ct_release(
            name="tiny_fixture",
            data_dir=fixture_dir,
            topic_candidates=["topics.xml"],
            qrel_candidates=["qrels.txt"],
            corpus_candidates=["trials"],
        )
    raise ValueError(
        f"Unsupported benchmark '{name}'. Choose from: trec_ct_2021, trec_ct_2022, sigir_2016, tiny_fixture."
    )
