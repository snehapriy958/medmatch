"""Unified benchmark evaluation harness for TREC CT 2021/2022, SIGIR 2016, and fixtures."""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
AI_SERVICE_DIR = REPO_ROOT / "services" / "ai-service"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(AI_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(AI_SERVICE_DIR))

from evaluation.benchmarks.llm_provider import (
    BaseLLMProvider,
    create_llm_provider,
    hash_response_schema,
)
from evaluation.benchmarks.loaders import (
    get_or_create_split,
    load_benchmark,
    subset_corpus,
)
from evaluation.benchmarks.metrics import (
    bootstrap_verdict_cis,
    compute_retrieval_metrics,
    compute_verdict_metrics,
    paired_bootstrap_ndcg10,
)
from evaluation.benchmarks.models import (
    VERDICT_LABELS,
    BenchmarkDataset,
    BenchmarkTopic,
    BenchmarkTrial,
    relevance_to_verdict,
)
from evaluation.benchmarks.retrievers import (
    CorpusBM25Retriever,
    CorpusHybridRRFRetriever,
    DenseCorpusRetriever,
    make_medcpt_encoders,
)

SUPPORTED_CONFIGS = (
    "bm25",
    "bm25_dedup",
    "bm25_dedup_stop",
    "dense_minilm",
    "hybrid_rrf",
    "hybrid_rrf_dedup",
    "hybrid_rrf_dedup_stop",
    "dense_medcpt",
)
DEFAULT_THRESHOLD = 0.75
DEFAULT_THRESHOLDS = [round(0.10 + 0.05 * i, 2) for i in range(19)]  # 0.10 .. 1.00
DEFAULT_MAX_TOPICS = 20
DEFAULT_STAGE2_ISOLATED_SIZE = 150
_VERDICT_PRIORITY = {"Eligible": 2, "Possibly Eligible": 1, "Not Eligible": 0}


def _medcpt_enabled(explicit_flag: bool | None = None) -> bool:
    if explicit_flag is not None:
        return explicit_flag
    env_val = os.getenv("ENABLE_MEDCPT", "").strip().lower()
    if env_val in {"1", "true", "yes", "on"}:
        return True
    try:
        from app.config.settings import settings

        return bool(settings.ENABLE_MEDCPT)
    except Exception:
        return False


def _peak_rss_mb() -> float:
    """Return current process peak resident set size (working set) in MiB."""
    if os.name == "nt":
        try:
            class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ("cb", ctypes.c_uint32),
                    ("PageFaultCount", ctypes.c_uint32),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            counters = _PROCESS_MEMORY_COUNTERS()
            counters.cb = ctypes.sizeof(_PROCESS_MEMORY_COUNTERS)
            kernel32 = ctypes.windll.kernel32
            psapi = ctypes.windll.psapi
            kernel32.GetCurrentProcess.restype = ctypes.c_void_p
            psapi.GetProcessMemoryInfo.argtypes = [
                ctypes.c_void_p,
                ctypes.POINTER(_PROCESS_MEMORY_COUNTERS),
                ctypes.c_uint32,
            ]
            psapi.GetProcessMemoryInfo.restype = ctypes.c_int
            handle = kernel32.GetCurrentProcess()
            if psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                return round(counters.PeakWorkingSetSize / (1024.0 * 1024.0), 2)
        except Exception:
            return 0.0
    try:
        import resource

        ru = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return round((ru / 1024.0) if sys.platform != "darwin" else (ru / (1024.0 * 1024.0)), 2)
    except Exception:
        return 0.0


def _evaluate_threshold_set(
    topic_candidates: dict[str, list[tuple[str, float]]],
    relevant_by_topic: dict[str, set[str]],
    threshold: float,
    max_candidates: int | None = None,
) -> dict[str, Any]:
    precisions: list[float] = []
    recalls: list[float] = []
    kept_counts: list[int] = []
    hits_counts: list[int] = []

    for topic_id, rel_ids in relevant_by_topic.items():
        # Same cosine distance definition as production matching_service.py / pgvector (<=>):
        # distance = 1.0 - cosine_similarity; keep rows where distance <= SIMILARITY_THRESHOLD.
        kept = [
            tid
            for tid, sim in topic_candidates[topic_id]
            if (1.0 - sim) <= threshold
        ]
        if max_candidates is not None:
            kept = kept[:max_candidates]
        kept_counts.append(len(kept))
        hits = sum(1 for tid in kept if tid in rel_ids)
        hits_counts.append(hits)
        prec = (hits / float(len(kept))) if kept else 0.0
        rec = hits / float(len(rel_ids))
        precisions.append(prec)
        recalls.append(rec)

    n = len(relevant_by_topic)
    mean_prec = (sum(precisions) / float(n)) if n > 0 else 0.0
    mean_rec = (sum(recalls) / float(n)) if n > 0 else 0.0
    f1 = (
        (2.0 * mean_prec * mean_rec) / (mean_prec + mean_rec)
        if (mean_prec + mean_rec) > 0.0
        else 0.0
    )
    avg_kept = (sum(kept_counts) / float(n)) if n > 0 else 0.0
    avg_hits = (sum(hits_counts) / float(n)) if n > 0 else 0.0
    return {
        "threshold": threshold,
        "precision": round(mean_prec, 4),
        "recall": round(mean_rec, 4),
        "f1": round(f1, 4),
        "avg_candidates_kept": round(avg_kept, 2),
        "mean_eligible_retrieved": round(avg_hits, 2),
    }


def sweep_similarity_threshold(
    retriever: DenseCorpusRetriever,
    dev_topics: list[BenchmarkTopic],
    qrels_by_topic: dict[str, dict[str, int]],
    min_relevance: int,
    top_k: int = 500,
    thresholds: list[float] | None = None,
    budget_max_candidates: int = 20,
) -> dict[str, Any]:
    """Sweep SIMILARITY_THRESHOLD on dev topics using production cosine distance (1 - cos_sim)."""
    sweep_grid = thresholds or DEFAULT_THRESHOLDS

    topic_candidates: dict[str, list[tuple[str, float]]] = {}
    relevant_by_topic: dict[str, set[str]] = {}
    for topic in dev_topics:
        grades = qrels_by_topic.get(topic.topic_id, {})
        rel_ids = {tid for tid, rel in grades.items() if rel >= min_relevance}
        if not rel_ids:
            continue
        relevant_by_topic[topic.topic_id] = rel_ids
        topic_candidates[topic.topic_id] = retriever.rank(topic.text, top_k=top_k)

    curve: list[dict[str, Any]] = []
    budget_curve: list[dict[str, Any]] = []
    best_point: dict[str, Any] | None = None
    best_budget_point: dict[str, Any] | None = None

    for threshold in sweep_grid:
        point = _evaluate_threshold_set(
            topic_candidates=topic_candidates,
            relevant_by_topic=relevant_by_topic,
            threshold=threshold,
            max_candidates=None,
        )
        curve.append(point)

        if best_point is None:
            best_point = point
        else:
            better_f1 = point["f1"] > best_point["f1"]
            tie_better_recall = (
                point["f1"] == best_point["f1"] and point["recall"] > best_point["recall"]
            )
            tie_closer_default = (
                point["f1"] == best_point["f1"]
                and point["recall"] == best_point["recall"]
                and abs(point["threshold"] - DEFAULT_THRESHOLD)
                < abs(best_point["threshold"] - DEFAULT_THRESHOLD)
            )
            if better_f1 or tie_better_recall or tie_closer_default:
                best_point = point

        budget_pt = _evaluate_threshold_set(
            topic_candidates=topic_candidates,
            relevant_by_topic=relevant_by_topic,
            threshold=threshold,
            max_candidates=budget_max_candidates,
        )
        budget_curve.append(budget_pt)

        # For fixed <=20 LLM budget, prefer highest recall (then precision, then tightest threshold)
        if 0.30 <= threshold <= 0.90:
            if best_budget_point is None:
                best_budget_point = budget_pt
            else:
                b_better = (budget_pt["f1"], budget_pt["recall"], budget_pt["precision"]) > (
                    best_budget_point["f1"],
                    best_budget_point["recall"],
                    best_budget_point["precision"],
                )
                b_tie_tighter = (
                    budget_pt["f1"] == best_budget_point["f1"]
                    and budget_pt["recall"] == best_budget_point["recall"]
                    and budget_pt["precision"] == best_budget_point["precision"]
                    and budget_pt["threshold"] < best_budget_point["threshold"]
                )
                if b_better or b_tie_tighter:
                    best_budget_point = budget_pt

    return {
        "evaluated_split": "dev",
        "evaluated_queries": len(relevant_by_topic),
        "top_k_pool": top_k,
        "applies_to": "dense_retrieval_only",
        "distance_metric": (
            "cosine_distance (1 - cosine_similarity), matching production "
            "trial_embeddings/criteria_embeddings pgvector <= SIMILARITY_THRESHOLD"
        ),
        "default_threshold": DEFAULT_THRESHOLD,
        "recommended_threshold": best_point["threshold"] if best_point else DEFAULT_THRESHOLD,
        "recommended_metrics": best_point,
        "curve": curve,
        "budget_max_candidates": budget_max_candidates,
        "budget_recommended_threshold": (
            best_budget_point["threshold"] if best_budget_point else DEFAULT_THRESHOLD
        ),
        "budget_recommended_metrics": best_budget_point,
        "budget_curve": budget_curve,
    }


def evaluate_threshold_budget_setting(
    retriever: DenseCorpusRetriever,
    topics: list[BenchmarkTopic],
    qrels_by_topic: dict[str, dict[str, int]],
    min_relevance: int,
    threshold: float,
    max_candidates: int = 20,
    top_k_pool: int = 500,
) -> dict[str, Any]:
    """Evaluate a chosen (threshold, max_candidates) setting on held-out topics."""
    topic_candidates: dict[str, list[tuple[str, float]]] = {}
    relevant_by_topic: dict[str, set[str]] = {}
    for topic in topics:
        grades = qrels_by_topic.get(topic.topic_id, {})
        rel_ids = {tid for tid, rel in grades.items() if rel >= min_relevance}
        if not rel_ids:
            continue
        relevant_by_topic[topic.topic_id] = rel_ids
        topic_candidates[topic.topic_id] = retriever.rank(topic.text, top_k=top_k_pool)
    stats = _evaluate_threshold_set(
        topic_candidates=topic_candidates,
        relevant_by_topic=relevant_by_topic,
        threshold=threshold,
        max_candidates=max_candidates,
    )
    stats["evaluated_queries"] = len(relevant_by_topic)
    stats["max_candidates_cap"] = max_candidates
    stats["top_k_pool"] = top_k_pool
    return stats


def _trial_to_criteria_dicts(trial: BenchmarkTrial) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    base = {
        "trial_id": trial.trial_id,
        "title": trial.title,
        "condition": trial.condition,
        "phase": trial.phase,
        "status": trial.status,
        "brief_summary": trial.brief_summary,
    }
    for text in trial.inclusion_criteria:
        rows.append({**base, "criteria_type": "INCLUSION", "description": text})
    for text in trial.exclusion_criteria:
        rows.append({**base, "criteria_type": "EXCLUSION", "description": text})
    if not rows:
        rows.append(
            {
                **base,
                "criteria_type": "ELIGIBILITY",
                "description": trial.eligibility_text or trial.brief_summary or trial.title,
            }
        )
    return rows


def _hash_prompt(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16]


def _validate_with_production(
    parsed_json: Any,
    expected_trial_ids: list[str],
) -> dict[str, str]:
    """Validate raw LLM JSON via production LLMService + MatchingService validators.

    Applies the production abstention fail-safe (EligibilityStatus.POSSIBLY_ELIGIBLE)
    whenever schema normalization, hallucinated ID, duplicate, or omission checks fail.
    """
    from app.exceptions.llm import InvalidLLMResponseError
    from app.schemas.eligibility import EligibilityStatus
    from app.services.llm_service import LLMService
    from app.services.matching_service import validate_llm_trial_results

    try:
        validated_results = LLMService.parse_eligibility_results(parsed_json)
        validate_llm_trial_results(
            llm_results=validated_results,
            expected_trial_ids=set(expected_trial_ids),
        )
        return {
            res.trial_ids_evaluated[0]: res.eligibility.value
            for res in validated_results
        }
    except (InvalidLLMResponseError, ValueError):
        return {
            tid: EligibilityStatus.POSSIBLY_ELIGIBLE.value
            for tid in expected_trial_ids
        }


class _RunCheckpoint:
    """Append-only JSONL checkpoint keyed on full cache identity for safe resume."""

    def __init__(self, path: Path | None) -> None:
        self.path = path
        self.completed: dict[tuple[str, str, str, str, str, float, str, str], str] = {}
        if self.path is not None and self.path.exists():
            with open(self.path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    rec = json.loads(line)
                    if not all(
                        k in rec
                        for k in ("model", "temperature", "schema_hash", "prompt_hash")
                    ):
                        # Ignore legacy incomplete records lacking cache-key fields
                        continue
                    key = self._make_key(
                        mode=str(rec["mode"]),
                        config=str(rec["config"]),
                        topic_id=str(rec["topic_id"]),
                        trial_id=str(rec["trial_id"]),
                        model=str(rec["model"]),
                        temperature=float(rec["temperature"]),
                        schema_hash=str(rec["schema_hash"]),
                        prompt_hash=str(rec["prompt_hash"]),
                    )
                    self.completed[key] = str(rec["verdict"])

    @staticmethod
    def _make_key(
        mode: str,
        config: str,
        topic_id: str,
        trial_id: str,
        model: str,
        temperature: float,
        schema_hash: str,
        prompt_hash: str,
    ) -> tuple[str, str, str, str, str, float, str, str]:
        return (
            mode,
            config,
            topic_id,
            trial_id,
            model,
            round(float(temperature), 4),
            schema_hash,
            prompt_hash,
        )

    def get(
        self,
        mode: str,
        config: str,
        topic_id: str,
        trial_id: str,
        model: str,
        temperature: float,
        schema_hash: str,
        prompt_hash: str,
    ) -> str | None:
        return self.completed.get(
            self._make_key(
                mode=mode,
                config=config,
                topic_id=topic_id,
                trial_id=trial_id,
                model=model,
                temperature=temperature,
                schema_hash=schema_hash,
                prompt_hash=prompt_hash,
            )
        )

    def record_many(
        self,
        mode: str,
        config: str,
        topic_id: str,
        verdicts: dict[str, str],
        model: str,
        temperature: float,
        schema_hash: str,
        prompt_hash: str,
    ) -> None:
        if not verdicts:
            return
        for trial_id, verdict in verdicts.items():
            key = self._make_key(
                mode=mode,
                config=config,
                topic_id=topic_id,
                trial_id=trial_id,
                model=model,
                temperature=temperature,
                schema_hash=schema_hash,
                prompt_hash=prompt_hash,
            )
            self.completed[key] = verdict

        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                for trial_id, verdict in verdicts.items():
                    f.write(
                        json.dumps(
                            {
                                "mode": mode,
                                "config": config,
                                "topic_id": topic_id,
                                "trial_id": trial_id,
                                "model": model,
                                "temperature": round(float(temperature), 4),
                                "schema_hash": schema_hash,
                                "prompt_hash": prompt_hash,
                                "verdict": verdict,
                            }
                        )
                        + "\n"
                    )
                f.flush()


def _write_json_atomic(path: Path | None, payload: dict[str, Any]) -> None:
    if path is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    tmp_path.replace(path)


def _evaluate_with_llm(
    provider: BaseLLMProvider,
    config_name: str,
    dataset: BenchmarkDataset,
    topics: list[BenchmarkTopic],
    ranked_by_topic: dict[str, list[str]],
    qrels_by_topic: dict[str, dict[str, int]],
    checkpoint: _RunCheckpoint,
    trials_per_topic: int = 5,
    batch_mode: str = "per_topic",
) -> tuple[dict[str, list[str]], dict[str, Any], dict[str, Any]]:
    """Run Stage-2 LLM reasoning over retrieved judged trials and re-rank Stage-1 results."""
    from app.rag.prompt_builder import PromptBuilder
    from app.services.llm_service import _LLMEligibilityItem

    provider.reset_stats()
    y_true: list[str] = []
    y_pred: list[str] = []
    reranked_by_topic: dict[str, list[str]] = {}
    schema = list[_LLMEligibilityItem]
    schema_digest = hash_response_schema(schema)
    model_id = f"{provider.provider_name}:{provider.model_name}"
    resumed_from_checkpoint = 0

    for topic in topics:
        stage1_ids = ranked_by_topic.get(topic.topic_id, [])
        topic_qrels = qrels_by_topic.get(topic.topic_id, {})

        judged_in_pool = [
            tid for tid in stage1_ids if tid in topic_qrels and tid in dataset.trials
        ][:trials_per_topic]

        if not judged_in_pool:
            reranked_by_topic[topic.topic_id] = list(stage1_ids)
            continue

        pred_map: dict[str, str] = {}
        if batch_mode == "per_pair":
            for tid in judged_in_pool:
                criteria_dicts = _trial_to_criteria_dicts(dataset.trials[tid])
                prompt = PromptBuilder.build_matching_prompt(
                    patient_note=topic.text,
                    retrieved_criteria=criteria_dicts,
                )
                p_hash = _hash_prompt(prompt)
                prev = checkpoint.get(
                    "end_to_end",
                    config_name,
                    topic.topic_id,
                    tid,
                    model=model_id,
                    temperature=provider.temperature,
                    schema_hash=schema_digest,
                    prompt_hash=p_hash,
                )
                if prev is not None:
                    pred_map[tid] = prev
                    resumed_from_checkpoint += 1
                else:
                    call_res = provider.generate_json(prompt, response_schema=schema)
                    pair_verdicts = _validate_with_production(call_res.parsed_json, [tid])
                    pred_map[tid] = pair_verdicts[tid]
                    checkpoint.record_many(
                        "end_to_end",
                        config_name,
                        topic.topic_id,
                        {tid: pair_verdicts[tid]},
                        model=model_id,
                        temperature=provider.temperature,
                        schema_hash=schema_digest,
                        prompt_hash=p_hash,
                    )
        else:
            criteria_dicts: list[dict[str, Any]] = []
            for tid in judged_in_pool:
                criteria_dicts.extend(_trial_to_criteria_dicts(dataset.trials[tid]))
            prompt = PromptBuilder.build_matching_prompt(
                patient_note=topic.text,
                retrieved_criteria=criteria_dicts,
            )
            p_hash = _hash_prompt(prompt)

            cached_batch: dict[str, str] = {}
            for tid in judged_in_pool:
                prev = checkpoint.get(
                    "end_to_end",
                    config_name,
                    topic.topic_id,
                    tid,
                    model=model_id,
                    temperature=provider.temperature,
                    schema_hash=schema_digest,
                    prompt_hash=p_hash,
                )
                if prev is not None:
                    cached_batch[tid] = prev

            if len(cached_batch) == len(judged_in_pool):
                pred_map.update(cached_batch)
                resumed_from_checkpoint += len(cached_batch)
            else:
                call_res = provider.generate_json(prompt, response_schema=schema)
                batch_verdicts = _validate_with_production(call_res.parsed_json, judged_in_pool)
                pred_map.update(batch_verdicts)
                checkpoint.record_many(
                    "end_to_end",
                    config_name,
                    topic.topic_id,
                    batch_verdicts,
                    model=model_id,
                    temperature=provider.temperature,
                    schema_hash=schema_digest,
                    prompt_hash=p_hash,
                )

        for tid in judged_in_pool:
            y_true.append(relevance_to_verdict(topic_qrels[tid], dataset_name=dataset.name))
            y_pred.append(pred_map.get(tid, "Possibly Eligible"))

        def _rerank_key(item: tuple[int, str]) -> tuple[int, int]:
            idx, tid = item
            verdict = pred_map.get(tid, "Possibly Eligible")
            return (-_VERDICT_PRIORITY.get(verdict, 1), idx)

        reranked_by_topic[topic.topic_id] = [
            tid for _, tid in sorted(enumerate(stage1_ids), key=_rerank_key)
        ]

    verdict_metrics = compute_verdict_metrics(
        y_true=y_true,
        y_pred=y_pred,
        labels=VERDICT_LABELS,
        dataset_spec=dataset.spec,
    )
    usage = provider.stats.to_dict()
    usage["resumed_from_checkpoint"] = resumed_from_checkpoint
    return reranked_by_topic, verdict_metrics, usage


def sample_balanced_judged_pairs(
    dataset: BenchmarkDataset,
    topics: list[BenchmarkTopic],
    qrels_by_topic: dict[str, dict[str, int]],
    sample_size: int = DEFAULT_STAGE2_ISOLATED_SIZE,
    seed: int = 42,
) -> list[tuple[BenchmarkTopic, BenchmarkTrial, str]]:
    """Sample a seeded, class-balanced set of gold-judged (topic, trial, verdict) pairs."""
    if sample_size <= 0:
        return []

    topic_map = {t.topic_id: t for t in topics}
    buckets: dict[str, list[tuple[BenchmarkTopic, BenchmarkTrial, str]]] = {}

    for topic_id in sorted(topic_map.keys()):
        topic = topic_map[topic_id]
        grades = qrels_by_topic.get(topic_id, {})
        for trial_id in sorted(grades.keys()):
            trial = dataset.trials.get(trial_id)
            if trial is None:
                continue
            verdict = relevance_to_verdict(grades[trial_id], dataset_name=dataset.name)
            buckets.setdefault(verdict, []).append((topic, trial, verdict))

    if not buckets:
        return []

    rng = random.Random(seed)
    for verdict in buckets:
        rng.shuffle(buckets[verdict])

    selected: list[tuple[BenchmarkTopic, BenchmarkTrial, str]] = []
    class_order = sorted(buckets.keys())
    cursors = {lbl: 0 for lbl in class_order}

    while len(selected) < sample_size:
        progressed = False
        for lbl in class_order:
            if len(selected) >= sample_size:
                break
            idx = cursors[lbl]
            if idx < len(buckets[lbl]):
                selected.append(buckets[lbl][idx])
                cursors[lbl] += 1
                progressed = True
        if not progressed:
            break

    return selected


def evaluate_stage2_isolated(
    provider: BaseLLMProvider,
    dataset: BenchmarkDataset,
    topics: list[BenchmarkTopic],
    qrels_by_topic: dict[str, dict[str, int]],
    checkpoint: _RunCheckpoint,
    sample_size: int = DEFAULT_STAGE2_ISOLATED_SIZE,
    seed: int = 42,
) -> dict[str, Any]:
    """Evaluate Stage-2 LLM directly on balanced gold-judged pairs (independent of Stage-1 retrieval)."""
    from app.rag.prompt_builder import PromptBuilder
    from app.services.llm_service import _LLMEligibilityItem

    pairs = sample_balanced_judged_pairs(
        dataset=dataset,
        topics=topics,
        qrels_by_topic=qrels_by_topic,
        sample_size=sample_size,
        seed=seed,
    )
    if not pairs:
        return {
            "mode": "stage2_isolated",
            "sample_size_requested": sample_size,
            "sample_size_evaluated": 0,
            "verdict_metrics": None,
            "llm_usage": None,
        }

    provider.reset_stats()
    schema = list[_LLMEligibilityItem]
    schema_digest = hash_response_schema(schema)
    model_id = f"{provider.provider_name}:{provider.model_name}"
    y_true: list[str] = []
    y_pred: list[str] = []
    resumed_from_checkpoint = 0
    class_counts: dict[str, int] = {}
    grade1_pred_counts: dict[str, int] = {"Eligible": 0, "Possibly Eligible": 0, "Not Eligible": 0}
    grade1_total = 0

    for topic, trial, gold_verdict in pairs:
        class_counts[gold_verdict] = class_counts.get(gold_verdict, 0) + 1
        criteria_dicts = _trial_to_criteria_dicts(trial)
        prompt = PromptBuilder.build_matching_prompt(
            patient_note=topic.text,
            retrieved_criteria=criteria_dicts,
        )
        p_hash = _hash_prompt(prompt)
        prev = checkpoint.get(
            "stage2_isolated",
            "gold_pairs",
            topic.topic_id,
            trial.trial_id,
            model=model_id,
            temperature=provider.temperature,
            schema_hash=schema_digest,
            prompt_hash=p_hash,
        )
        if prev is not None:
            pred = prev
            resumed_from_checkpoint += 1
        else:
            call_res = provider.generate_json(prompt, response_schema=schema)
            parsed = _validate_with_production(call_res.parsed_json, [trial.trial_id])
            pred = parsed[trial.trial_id]
            checkpoint.record_many(
                "stage2_isolated",
                "gold_pairs",
                topic.topic_id,
                {trial.trial_id: pred},
                model=model_id,
                temperature=provider.temperature,
                schema_hash=schema_digest,
                prompt_hash=p_hash,
            )

        y_true.append(gold_verdict)
        y_pred.append(pred)
        raw_grade = qrels_by_topic.get(topic.topic_id, {}).get(trial.trial_id)
        if raw_grade == 1:
            grade1_total += 1
            if pred in grade1_pred_counts:
                grade1_pred_counts[pred] += 1

    verdict_metrics = compute_verdict_metrics(
        y_true=y_true,
        y_pred=y_pred,
        labels=VERDICT_LABELS,
        dataset_spec=dataset.spec,
    )
    verdict_metrics["ci_95"] = bootstrap_verdict_cis(
        y_true=y_true,
        y_pred=y_pred,
        dataset_spec=dataset.spec,
        seed=seed,
    )
    excluded_grade1_breakdown = None
    if grade1_total > 0:
        excluded_grade1_breakdown = {
            "total_grade1_excluded": grade1_total,
            "recall_as_not_eligible": round(grade1_pred_counts["Not Eligible"] / float(grade1_total), 4),
            "predicted_distribution": grade1_pred_counts,
        }
    usage = provider.stats.to_dict()
    usage["resumed_from_checkpoint"] = resumed_from_checkpoint

    return {
        "mode": "stage2_isolated",
        "reasoning": f"{provider.provider_name}:{provider.model_name}",
        "note": (
            "This sample is class-balanced across gold verdict classes, so accuracy does not "
            "reflect real-world prevalence; per-class recall and macro-F1 are the headline numbers."
        ),
        "seed": seed,
        "sample_size_requested": sample_size,
        "sample_size_evaluated": len(pairs),
        "gold_class_distribution": class_counts,
        "excluded_grade1_breakdown": excluded_grade1_breakdown,
        "verdict_metrics": verdict_metrics,
        "llm_usage": usage,
    }


def _build_retrievers(
    configs: list[str],
    dataset: BenchmarkDataset,
    cache_dir: Path,
    enable_medcpt: bool,
) -> dict[str, tuple[Any, float, dict[str, Any] | None]]:
    built: dict[str, tuple[Any, float, dict[str, Any] | None]] = {}
    bm25_family = {"bm25", "bm25_dedup", "bm25_dedup_stop"}
    hybrid_family = {"hybrid_rrf", "hybrid_rrf_dedup", "hybrid_rrf_dedup_stop"}
    need_any_bm25 = any(c in bm25_family or c in hybrid_family for c in configs)
    need_minilm = "dense_minilm" in configs or any(c in hybrid_family for c in configs)

    base_bm25: CorpusBM25Retriever | None = None
    base_bm25_time = 0.0
    base_bm25_meta: dict[str, Any] | None = None

    if need_any_bm25:
        t0 = time.perf_counter()
        base_bm25 = CorpusBM25Retriever(dataset.trials)
        base_bm25_time = round(time.perf_counter() - t0, 4)
        base_bm25_meta = {"index_peak_rss_mb": _peak_rss_mb()}
        if "bm25" in configs:
            built["bm25"] = (base_bm25, base_bm25_time, base_bm25_meta)
        if "bm25_dedup" in configs or "hybrid_rrf_dedup" in configs:
            dedup_ret = CorpusBM25Retriever(
                dataset.trials, dedup_query=True, shared_from=base_bm25
            )
            if "bm25_dedup" in configs:
                built["bm25_dedup"] = (dedup_ret, base_bm25_time, base_bm25_meta)
        else:
            dedup_ret = None
        if "bm25_dedup_stop" in configs or "hybrid_rrf_dedup_stop" in configs:
            dedup_stop_ret = CorpusBM25Retriever(
                dataset.trials,
                dedup_query=True,
                use_extended_stopwords=True,
                shared_from=base_bm25,
            )
            if "bm25_dedup_stop" in configs:
                built["bm25_dedup_stop"] = (dedup_stop_ret, base_bm25_time, base_bm25_meta)
        else:
            dedup_stop_ret = None
    else:
        dedup_ret = None
        dedup_stop_ret = None

    if need_minilm:
        t0 = time.perf_counter()
        minilm = DenseCorpusRetriever(
            trials=dataset.trials,
            model_key="all-MiniLM-L6-v2",
            cache_dir=cache_dir,
            pooling="mean",
        )
        built["dense_minilm"] = (
            minilm,
            round(time.perf_counter() - t0, 4),
            minilm.embedding_metadata,
        )

    hybrid_specs = [
        ("hybrid_rrf", base_bm25),
        ("hybrid_rrf_dedup", dedup_ret),
        ("hybrid_rrf_dedup_stop", dedup_stop_ret),
    ]
    for h_name, bm25_variant in hybrid_specs:
        if h_name in configs and bm25_variant is not None:
            t0 = time.perf_counter()
            dense_obj, dense_t, dense_meta = built["dense_minilm"]
            hybrid = CorpusHybridRRFRetriever(
                dense_retriever=dense_obj, bm25_retriever=bm25_variant
            )
            built[h_name] = (
                hybrid,
                round(dense_t + base_bm25_time + (time.perf_counter() - t0), 4),
                dense_meta,
            )

    if "dense_medcpt" in configs and enable_medcpt:
        t0 = time.perf_counter()
        q_fn, a_fn = make_medcpt_encoders()
        medcpt = DenseCorpusRetriever(
            trials=dataset.trials,
            model_key="ncbi-MedCPT",
            encode_batch_fn=a_fn,
            query_encode_batch_fn=q_fn,
            cache_dir=cache_dir,
            max_token_length=512,
            pooling="cls",
            query_encoder_name="ncbi/MedCPT-Query-Encoder",
            article_encoder_name="ncbi/MedCPT-Article-Encoder",
        )
        built["dense_medcpt"] = (
            medcpt,
            round(time.perf_counter() - t0, 4),
            medcpt.embedding_metadata,
        )

    return built


def run_evaluation(
    dataset_name: str,
    configs: list[str],
    data_dir: str | Path | None = None,
    cache_dir: str | Path | None = None,
    split_path: str | Path | None = None,
    split_seed: int = 42,
    dev_ratio: float = 0.4,
    corpus_subset: int | None = None,
    top_k: int = 500,
    min_relevance: int | None = None,
    max_topics: int | None = DEFAULT_MAX_TOPICS,
    enable_medcpt: bool | None = None,
    run_threshold_sweep: bool = True,
    with_llm: bool = False,
    llm_provider: BaseLLMProvider | None = None,
    llm_provider_name: str | None = None,
    llm_model_name: str | None = None,
    llm_rpm: float | None = None,
    llm_trials_per_topic: int = 5,
    llm_batch_mode: str = "per_topic",
    stage2_isolated_size: int = DEFAULT_STAGE2_ISOLATED_SIZE,
    output_path: str | Path | None = None,
    checkpoint_path: str | Path | None = None,
    eval_split: str = "test",
    save_rankings: bool = False,
    stage2_isolated_only: bool = False,
) -> dict[str, Any]:
    """Run retrieval (on test or dev topics) and optional resumable LLM reasoning (up to max_topics)."""
    if eval_split not in {"test", "dev"}:
        raise ValueError(f"eval_split must be 'test' or 'dev', got '{eval_split}'.")
    raw_dataset = load_benchmark(dataset_name, data_dir=data_dir)
    dataset, corpus_meta = subset_corpus(raw_dataset, max_trials=corpus_subset, seed=split_seed)
    assert dataset.spec is not None

    effective_min_rel = (
        min_relevance if min_relevance is not None else dataset.spec.retrieval_min_relevance
    )
    dev_topics, test_topics, split_meta = get_or_create_split(
        dataset=dataset,
        split_path=split_path,
        dev_ratio=dev_ratio,
        seed=split_seed,
    )
    target_topics = test_topics if eval_split == "test" else dev_topics

    # --max-topics applies ONLY to LLM runs; retrieval-only runs always use all target_topics.
    llm_topics = (
        target_topics[:max_topics]
        if (max_topics is not None and max_topics > 0)
        else list(target_topics)
    )

    qrels_by_topic = dataset.qrels_by_topic()
    all_target_qrels = {t.topic_id: qrels_by_topic.get(t.topic_id, {}) for t in target_topics}
    llm_test_qrels = {t.topic_id: qrels_by_topic.get(t.topic_id, {}) for t in llm_topics}
    dev_qrels = {t.topic_id: qrels_by_topic.get(t.topic_id, {}) for t in dev_topics}
    test_qrels = {t.topic_id: qrels_by_topic.get(t.topic_id, {}) for t in test_topics}

    medcpt_on = _medcpt_enabled(enable_medcpt)
    resolved_cache = (
        Path(cache_dir)
        if cache_dir is not None
        else REPO_ROOT / "evaluation" / ".cache" / dataset.name
    )

    build_list = list(configs)
    if run_threshold_sweep and "dense_minilm" not in build_list and not stage2_isolated_only:
        build_list.append("dense_minilm")
    retrievers = (
        {}
        if stage2_isolated_only
        else _build_retrievers(
            configs=build_list,
            dataset=dataset,
            cache_dir=resolved_cache,
            enable_medcpt=medcpt_on,
        )
    )

    threshold_sweep_result = None
    if run_threshold_sweep and "dense_minilm" in retrievers:
        minilm_ret, _, _ = retrievers["dense_minilm"]
        threshold_sweep_result = sweep_similarity_threshold(
            retriever=minilm_ret,
            dev_topics=dev_topics,
            qrels_by_topic=dev_qrels,
            min_relevance=effective_min_rel,
            top_k=top_k,
        )
        if eval_split == "test":
            chosen_budget_t = float(
                threshold_sweep_result.get("budget_recommended_threshold", DEFAULT_THRESHOLD)
            )
            threshold_sweep_result["test_budget_confirmation"] = evaluate_threshold_budget_setting(
                retriever=minilm_ret,
                topics=test_topics,
                qrels_by_topic=test_qrels,
                min_relevance=effective_min_rel,
                threshold=chosen_budget_t,
                max_candidates=20,
                top_k_pool=top_k,
            )

    active_provider: BaseLLMProvider | None = None
    if with_llm:
        active_provider = llm_provider or create_llm_provider(
            provider=llm_provider_name,
            model_name=llm_model_name,
            cache_dir=resolved_cache.parent / "llm",
            rpm_limit=llm_rpm,
        )

    out_file = Path(output_path) if output_path is not None else None
    resolved_ckpt = (
        Path(checkpoint_path)
        if checkpoint_path is not None
        else (out_file.with_suffix(".checkpoint.jsonl") if out_file is not None else None)
    )
    checkpoint = _RunCheckpoint(resolved_ckpt if with_llm else None)

    runs: list[dict[str, Any]] = []
    ranked_test_by_config: dict[str, dict[str, list[str]]] = {}
    test_per_topic_by_config: dict[str, dict[str, Any]] = {}
    paired_comparisons: list[dict[str, Any]] = []
    llm_totals: dict[str, Any] = {
        "live_calls": 0,
        "cache_hits": 0,
        "total_requests": 0,
        "approx_input_tokens": 0,
        "approx_output_tokens": 0,
        "approx_total_tokens": 0,
        "retries": 0,
        "retries_by_cause": {"429": 0, "5xx": 0, "timeout": 0, "transport": 0},
        "errors": 0,
    }

    def _accumulate_llm_usage(totals: dict[str, Any], usage: dict[str, Any]) -> None:
        for key, val in totals.items():
            if key == "retries_by_cause":
                cause_totals = totals["retries_by_cause"]
                for cause, cnt in (usage.get("retries_by_cause") or {}).items():
                    cause_totals[cause] = cause_totals.get(cause, 0) + int(cnt)
            elif isinstance(val, int):
                totals[key] = val + int(usage.get(key, 0))
    stage2_isolated_result: dict[str, Any] | None = None

    def _build_report(partial: bool = False, interrupted_error: str | None = None) -> dict[str, Any]:
        return {
            "schema_version": "1c",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "partial": partial,
            "interrupted_error": interrupted_error,
            "dataset": dataset.name,
            "dataset_citation": dataset.spec.citation,
            "relevant_definition": dataset.spec.relevant_definition,
            "qrel_semantics": dataset.spec.qrel_semantics,
            "corpus_size_total": corpus_meta["corpus_size_total"],
            "corpus_size_used": corpus_meta["corpus_size_used"],
            "judged_trials_count": corpus_meta["judged_trials_count"],
            "corpus_subset_requested": corpus_subset,
            "num_topics_total": len(dataset.topics),
            "num_test_topics_evaluated": len(test_topics),
            "num_llm_topics_evaluated": len(llm_topics) if with_llm else 0,
            "max_topics_llm": max_topics,
            "num_qrels": len(dataset.qrels),
            "split": split_meta,
            "top_k": top_k,
            "min_relevance": effective_min_rel,
            "medcpt_enabled": medcpt_on,
            "with_llm": with_llm,
            "checkpoint_file": str(resolved_ckpt) if (with_llm and resolved_ckpt) else None,
            "llm_usage_summary": llm_totals if with_llm else None,
            "dev_threshold_sweep": threshold_sweep_result,
            "runs": runs,
            "paired_comparisons": paired_comparisons,
            "stage2_isolated": stage2_isolated_result,
        }

    try:
        if not stage2_isolated_only:
            for config_name in configs:
                if config_name == "dense_medcpt" and not medcpt_on:
                    runs.append(
                        {
                            "config": "dense_medcpt",
                            "split": "test",
                            "reasoning": "none",
                            "skipped": True,
                            "reason": "MedCPT disabled (set ENABLE_MEDCPT=true or pass --enable-medcpt).",
                            "retrieval": None,
                            "verdict_metrics": None,
                        }
                    )
                    _write_json_atomic(out_file, _build_report(partial=True))
                    continue

                retriever, index_time_s, emb_meta = retrievers[config_name]
                index_peak_rss_mb = (
                    emb_meta.get("index_peak_rss_mb")
                    if isinstance(emb_meta, dict) and "index_peak_rss_mb" in emb_meta
                    else _peak_rss_mb()
                )
                query_start = time.perf_counter()
                ranked_all: dict[str, list[str]] = {}
                for topic in target_topics:
                    ranked_pairs = retriever.rank(topic.text, top_k=top_k)
                    ranked_all[topic.topic_id] = [tid for tid, _ in ranked_pairs]
                query_time_s = round(time.perf_counter() - query_start, 4)

                retrieval_metrics = compute_retrieval_metrics(
                    ranked_by_topic=ranked_all,
                    qrels_by_topic=all_target_qrels,
                    ks=(10, 20, 50, 100, 500),
                    min_relevance=effective_min_rel,
                )

                runs.append(
                    {
                        "config": config_name,
                        "split": eval_split,
                        "reasoning": "none",
                        "skipped": False,
                        "topics_evaluated": len(target_topics),
                        "index_time_seconds": index_time_s,
                        "index_peak_rss_mb": index_peak_rss_mb,
                        "query_time_seconds": query_time_s,
                        "embedding_metadata": emb_meta if (isinstance(emb_meta, dict) and "model_key" in emb_meta) else None,
                        "retrieval": retrieval_metrics,
                        "verdict_metrics": None,
                        "llm_usage": None,
                    }
                )
                ranked_test_by_config[config_name] = ranked_all
                test_per_topic_by_config[config_name] = retrieval_metrics["per_topic"]
                _write_json_atomic(out_file, _build_report(partial=True))

                if active_provider is not None:
                    llm_start = time.perf_counter()
                    reranked_llm, verdict_metrics, usage_dict = _evaluate_with_llm(
                        provider=active_provider,
                        config_name=config_name,
                        dataset=dataset,
                        topics=llm_topics,
                        ranked_by_topic=ranked_all,
                        qrels_by_topic=llm_test_qrels,
                        checkpoint=checkpoint,
                        trials_per_topic=llm_trials_per_topic,
                        batch_mode=llm_batch_mode,
                    )
                    llm_time_s = round(time.perf_counter() - llm_start, 4)
                    reranked_retrieval = compute_retrieval_metrics(
                        ranked_by_topic=reranked_llm,
                        qrels_by_topic=llm_test_qrels,
                        ks=(10, 20, 50, 100, 500),
                        min_relevance=effective_min_rel,
                    )

                    _accumulate_llm_usage(llm_totals, usage_dict)

                    runs.append(
                        {
                            "config": config_name,
                            "split": "test",
                            "reasoning": f"{active_provider.provider_name}:{active_provider.model_name}",
                            "skipped": False,
                            "topics_evaluated": len(llm_topics),
                            "index_time_seconds": index_time_s,
                            "query_time_seconds": round(query_time_s + llm_time_s, 4),
                            "embedding_metadata": emb_meta,
                            "retrieval": reranked_retrieval,
                            "verdict_metrics": verdict_metrics,
                            "llm_usage": usage_dict,
                        }
                    )
                    _write_json_atomic(out_file, _build_report(partial=True))

        if active_provider is not None and stage2_isolated_size > 0:
            stage2_isolated_result = evaluate_stage2_isolated(
                provider=active_provider,
                dataset=dataset,
                topics=llm_topics,
                qrels_by_topic=llm_test_qrels,
                checkpoint=checkpoint,
                sample_size=stage2_isolated_size,
                seed=split_seed,
            )
            iso_usage = stage2_isolated_result.get("llm_usage") or {}
            _accumulate_llm_usage(llm_totals, iso_usage)

        # Paired bootstrap significance comparisons between retrieval configs on test topics
        evaluated_cfg_names = list(test_per_topic_by_config.keys())
        for idx_a in range(len(evaluated_cfg_names)):
            for idx_b in range(idx_a + 1, len(evaluated_cfg_names)):
                cfg_a = evaluated_cfg_names[idx_a]
                cfg_b = evaluated_cfg_names[idx_b]
                paired_comparisons.append(
                    paired_bootstrap_ndcg10(
                        scores_a=test_per_topic_by_config[cfg_a],
                        scores_b=test_per_topic_by_config[cfg_b],
                        config_a=cfg_a,
                        config_b=cfg_b,
                        seed=split_seed,
                    )
                )

        # Full-dataset ("all_topics") retrieval rows, labeled separately from the test split
        if eval_split == "test" and len(dataset.topics) > len(test_topics):
            for config_name in evaluated_cfg_names:
                retriever, index_time_s, emb_meta = retrievers[config_name]
                index_peak_rss_mb = (
                    emb_meta.get("index_peak_rss_mb")
                    if isinstance(emb_meta, dict) and "index_peak_rss_mb" in emb_meta
                    else _peak_rss_mb()
                )
                dev_q_start = time.perf_counter()
                ranked_combined = dict(ranked_test_by_config[config_name])
                for topic in dev_topics:
                    ranked_pairs = retriever.rank(topic.text, top_k=top_k)
                    ranked_combined[topic.topic_id] = [tid for tid, _ in ranked_pairs]
                dev_query_s = round(time.perf_counter() - dev_q_start, 4)

                if save_rankings:
                    _write_json_atomic(
                        resolved_cache / f"rankings_{config_name}.json",
                        ranked_combined,
                    )

                all_topics_metrics = compute_retrieval_metrics(
                    ranked_by_topic=ranked_combined,
                    qrels_by_topic=qrels_by_topic,
                    ks=(10, 20, 50, 100, 500),
                    min_relevance=effective_min_rel,
                )
                runs.append(
                    {
                        "config": config_name,
                        "split": "all_topics",
                        "note": (
                            f"All {len(dataset.topics)} dataset topics (dev + test); "
                            f"separate from the {len(test_topics)}-topic held-out test split."
                        ),
                        "reasoning": "none",
                        "skipped": False,
                        "topics_evaluated": len(dataset.topics),
                        "index_time_seconds": index_time_s,
                        "index_peak_rss_mb": index_peak_rss_mb,
                        "query_time_seconds": dev_query_s,
                        "embedding_metadata": emb_meta if (isinstance(emb_meta, dict) and "model_key" in emb_meta) else None,
                        "retrieval": all_topics_metrics,
                        "verdict_metrics": None,
                        "llm_usage": None,
                    }
                )

        final_report = _build_report(partial=False)
        _write_json_atomic(out_file, final_report)
        return final_report

    except Exception as exc:
        _write_json_atomic(out_file, _build_report(partial=True, interrupted_error=str(exc)))
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="MedMatch Public Benchmark Evaluation Harness"
    )
    parser.add_argument(
        "--dataset",
        default="tiny_fixture",
        choices=["trec_ct_2021", "trec_ct_2022", "sigir_2016", "tiny_fixture"],
        help="Benchmark dataset to evaluate.",
    )
    parser.add_argument(
        "--data-dir",
        default=None,
        help="Path to the local benchmark directory (overrides MEDMATCH_EVAL_DATA_DIR).",
    )
    parser.add_argument(
        "--configs",
        nargs="+",
        default=list(SUPPORTED_CONFIGS),
        choices=list(SUPPORTED_CONFIGS),
        help="Retrieval configurations to run.",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=500,
        help="Maximum candidate trials retrieved per topic.",
    )
    parser.add_argument(
        "--min-relevance",
        type=int,
        default=None,
        help="Override dataset-specific minimum qrel grade for Recall/MRR.",
    )
    parser.add_argument(
        "--corpus-subset",
        type=int,
        default=None,
        help="Deterministically subsample trial corpus to N trials (retaining all judged trials).",
    )
    parser.add_argument(
        "--split-file",
        default=None,
        help="Optional explicit path for the dev/test split JSON file.",
    )
    parser.add_argument(
        "--split-seed",
        type=int,
        default=42,
        help="Random seed for dev/test split and corpus subsetting.",
    )
    parser.add_argument(
        "--dev-ratio",
        type=float,
        default=0.4,
        help="Fraction of topics assigned to dev split for threshold tuning.",
    )
    parser.add_argument(
        "--max-topics",
        type=int,
        default=DEFAULT_MAX_TOPICS,
        help="Maximum test topics for LLM runs (default: 20; pass 0 for all). Retrieval-only runs always use all test topics.",
    )
    parser.add_argument(
        "--enable-medcpt",
        action="store_true",
        default=None,
        help="Enable MedCPT biomedical encoder (or set ENABLE_MEDCPT=true).",
    )
    parser.add_argument(
        "--no-threshold-sweep",
        action="store_true",
        help="Skip SIMILARITY_THRESHOLD sweep on the dev split.",
    )
    parser.add_argument(
        "--with-llm",
        action="store_true",
        help="Run Stage-2 LLM reasoning evaluation alongside retrieval-only baselines.",
    )
    parser.add_argument(
        "--llm-provider",
        default=None,
        choices=["gemini", "ollama"],
        help="LLM provider (overrides EVAL_LLM_PROVIDER, default gemini).",
    )
    parser.add_argument(
        "--llm-model",
        default=None,
        help="Override model name (defaults to settings.LLM_MODEL for gemini or llama3.1 for ollama).",
    )
    parser.add_argument(
        "--llm-rpm",
        type=float,
        default=None,
        help="Requests-per-minute rate limit for live LLM calls (default 10 for gemini, 0 for ollama).",
    )
    parser.add_argument(
        "--llm-trials-per-topic",
        type=int,
        default=5,
        help="Maximum retrieved judged trials evaluated by the LLM per topic.",
    )
    parser.add_argument(
        "--llm-batch-mode",
        default="per_topic",
        choices=["per_topic", "per_pair"],
        help="Prompt batching mode: per_topic (1 call/topic) or per_pair (1 call/pair).",
    )
    parser.add_argument(
        "--stage2-isolated-size",
        type=int,
        default=DEFAULT_STAGE2_ISOLATED_SIZE,
        help="Balanced gold-judged pairs count for Stage-2 isolated evaluation (0 to skip).",
    )
    parser.add_argument(
        "--checkpoint",
        default=None,
        help="Optional JSONL checkpoint file for resuming interrupted LLM runs.",
    )
    parser.add_argument(
        "--cache-dir",
        default=None,
        help="Directory for caching dense .npy corpus embeddings.",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Output JSON results path.",
    )
    parser.add_argument(
        "--eval-split",
        default="test",
        choices=["test", "dev"],
        help="Split to evaluate retrieval configs on ('test' default, or 'dev' for variant selection).",
    )
    parser.add_argument(
        "--save-rankings",
        action="store_true",
        help="Save per-topic ranked trial IDs under cache-dir for Stage-2 reranking.",
    )
    parser.add_argument(
        "--stage2-isolated-only",
        action="store_true",
        help="Run Stage-2 isolated gold-pair LLM evaluation only (skip Stage-1 retrieval and end-to-end mode).",
    )

    args = parser.parse_args(argv)
    default_name = (
        "smoke_test_1c.json"
        if args.dataset == "tiny_fixture"
        else f"{args.dataset}_1c.json"
    )
    out_path = (
        Path(args.output)
        if args.output
        else REPO_ROOT / "evaluation" / "results" / default_name
    )

    report = run_evaluation(
        dataset_name=args.dataset,
        configs=args.configs,
        data_dir=args.data_dir,
        cache_dir=args.cache_dir,
        split_path=args.split_file,
        split_seed=args.split_seed,
        dev_ratio=args.dev_ratio,
        corpus_subset=args.corpus_subset,
        top_k=args.top_k,
        min_relevance=args.min_relevance,
        max_topics=args.max_topics,
        enable_medcpt=args.enable_medcpt,
        run_threshold_sweep=not args.no_threshold_sweep,
        with_llm=args.with_llm,
        llm_provider_name=args.llm_provider,
        llm_model_name=args.llm_model,
        llm_rpm=args.llm_rpm,
        llm_trials_per_topic=args.llm_trials_per_topic,
        llm_batch_mode=args.llm_batch_mode,
        stage2_isolated_size=args.stage2_isolated_size,
        output_path=out_path,
        checkpoint_path=args.checkpoint,
        eval_split=args.eval_split,
        save_rankings=args.save_rankings,
        stage2_isolated_only=args.stage2_isolated_only,
    )
    print(f"Wrote benchmark results to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
