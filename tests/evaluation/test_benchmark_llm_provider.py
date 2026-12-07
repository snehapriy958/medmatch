"""Unit tests for Phase 1c LLM provider, production validation, Stage-2 CIs, and safe resume."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from pydantic import BaseModel

from evaluation.benchmarks.llm_provider import (
    BaseLLMProvider,
    GeminiProvider,
    LLMDiskCache,
    OllamaProvider,
    create_llm_provider,
)
from evaluation.benchmarks.run_benchmark import (
    DEFAULT_STAGE2_ISOLATED_SIZE,
    run_evaluation,
)


class _SchemaA(BaseModel):
    eligibility: str


class _SchemaB(BaseModel):
    eligibility: str
    confidence: float


class _FakeProvider(BaseLLMProvider):
    provider_name = "fake"

    def __init__(
        self,
        responses_by_substr: dict[str, list[dict]],
        model_name: str = "fake-model-v1",
        **kwargs,
    ) -> None:
        self.responses_by_substr = responses_by_substr
        self.calls_made = 0
        self.fail_on_substr: str | None = kwargs.pop("fail_on_substr", None)
        super().__init__(model_name=model_name, **kwargs)

    def _invoke_live(
        self,
        prompt: str,
        response_schema=None,
        temperature: float = 0.0,
    ) -> tuple[str, int, int]:
        self.calls_made += 1
        if self.fail_on_substr and self.fail_on_substr in prompt:
            raise RuntimeError("Daily quota exceeded (non-retryable test)")
        if self.calls_made == 1 and self.responses_by_substr.get("__fail_once__"):
            self.responses_by_substr["__fail_once__"] = []
            raise RuntimeError("429 RESOURCE_EXHAUSTED rate limit")
        for key, payload in self.responses_by_substr.items():
            if key != "__fail_once__" and key in prompt:
                return json.dumps(payload), 100, 50
        return json.dumps([]), 100, 10


def _valid_item(trial_id: str, eligibility: str = "Eligible") -> dict:
    return {
        "eligibility": eligibility,
        "confidence": 0.9,
        "trial_ids_evaluated": [trial_id],
        "reasoning": f"Evaluated {trial_id}.",
    }


def test_llm_disk_cache_key_includes_temperature_and_schema_hash(tmp_path: Path):
    cache = LLMDiskCache(cache_dir=tmp_path / "llm_cache")
    k_base = cache.make_key("gemini:2.5", "prompt", temperature=0.0, response_schema=_SchemaA)
    k_same = cache.make_key("gemini:2.5", "prompt", temperature=0.0, response_schema=_SchemaA)
    k_temp = cache.make_key("gemini:2.5", "prompt", temperature=0.3, response_schema=_SchemaA)
    k_schema = cache.make_key("gemini:2.5", "prompt", temperature=0.0, response_schema=_SchemaB)

    assert k_base == k_same
    assert k_base != k_temp
    assert k_base != k_schema
    assert k_temp != k_schema


def test_llm_disk_cache_and_rate_limit_backoff(tmp_path: Path):
    sleeps: list[float] = []
    now = {"t": 10.0}

    def fake_sleep(secs: float) -> None:
        sleeps.append(secs)
        now["t"] += secs

    def fake_clock() -> float:
        return now["t"]

    cache = LLMDiskCache(cache_dir=tmp_path / "llm_cache")
    provider = _FakeProvider(
        responses_by_substr={
            "__fail_once__": [1],
            "EGFR": [_valid_item("NCT00000001", "Eligible")],
        },
        cache=cache,
        rpm_limit=10.0,
        max_retries=2,
        base_backoff_seconds=1.5,
        sleep_fn=fake_sleep,
        clock_fn=fake_clock,
    )

    res1 = provider.generate_json("Evaluate EGFR patient", response_schema=_SchemaA)
    assert res1.cache_hit is False
    assert res1.parsed_json[0]["eligibility"] == "Eligible"
    assert sleeps == [1.5, 4.5]
    assert provider.stats.retries == 1
    assert provider.stats.live_calls == 1

    res2 = provider.generate_json("Evaluate EGFR patient", response_schema=_SchemaA)
    assert res2.cache_hit is True
    assert provider.stats.cache_hits == 1
    assert sleeps == [1.5, 4.5]

    res_diff_schema = provider.generate_json("Evaluate EGFR patient", response_schema=_SchemaB)
    assert res_diff_schema.cache_hit is False
    assert len(sleeps) == 3
    assert sleeps[2] == pytest.approx(6.0)


def test_provider_env_var_switching_and_ollama(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("EVAL_LLM_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen2.5:7b")
    prov = create_llm_provider(cache_dir=tmp_path / "cache")
    assert isinstance(prov, OllamaProvider)
    assert prov.model_name == "qwen2.5:7b"

    fake_resp = MagicMock()
    fake_resp.json.return_value = {
        "response": json.dumps([_valid_item("T1", "Eligible")]),
        "prompt_eval_count": 42,
        "eval_count": 18,
    }
    fake_resp.raise_for_status.return_value = None

    with patch("evaluation.benchmarks.llm_provider.httpx.Client") as mock_client_cls:
        mock_client_cls.return_value.__enter__.return_value.post.return_value = fake_resp
        out = prov.generate_json("Evaluate T1")
        assert out.input_tokens == 42
        assert out.output_tokens == 18
        assert out.parsed_json[0]["eligibility"] == "Eligible"

    monkeypatch.setenv("EVAL_LLM_PROVIDER", "gemini")
    gem = create_llm_provider(cache_dir=tmp_path / "cache")
    assert isinstance(gem, GeminiProvider)


def test_eval_production_validator_abstains_on_hallucinated_duplicate_and_omitted_ids(
    tmp_path: Path,
):
    """Hallucinated trial_id, duplicate trial_id, and omissions trigger production Possibly Eligible abstention."""
    # Test split of tiny_fixture (seed=42) has topics "1" (4 judged trials) and "3" (3 judged trials).
    # Topic "1": returns hallucinated NCT99999999 -> full batch rejected -> 4 Possibly Eligible abstentions
    # Topic "3": returns duplicate NCT00000005 and omits NCT00000002 -> rejected -> 3 Possibly Eligible abstentions
    # Stage-2 isolated: returns hallucinated NCT99999999 on every gold pair -> 100% Possibly Eligible abstention
    cache = LLMDiskCache(cache_dir=tmp_path / "llm_cache")
    provider = _FakeProvider(
        responses_by_substr={
            "58-year-old female with Stage IV": [
                _valid_item("NCT00000001", "Eligible"),
                _valid_item("NCT00000002", "Not Eligible"),
                _valid_item("NCT00000003", "Not Eligible"),
                _valid_item("NCT99999999", "Eligible"),  # hallucinated + omits NCT00000004
            ],
            "47-year-old female with metastatic": [
                _valid_item("NCT00000005", "Eligible"),
                _valid_item("NCT00000005", "Eligible"),  # duplicate + omits NCT00000002, NCT00000006
            ],
        },
        cache=cache,
        rpm_limit=0.0,
    )

    report = run_evaluation(
        dataset_name="tiny_fixture",
        configs=["bm25"],
        split_path=tmp_path / "split.json",
        cache_dir=tmp_path / "emb_cache",
        run_threshold_sweep=False,
        with_llm=True,
        max_topics=2,
        llm_provider=provider,
        stage2_isolated_size=4,
    )

    llm_run = report["runs"][1]
    vm = llm_run["verdict_metrics"]
    assert vm["total"] == 7
    assert vm["abstention_count"] == 7
    assert vm["abstention_rate"] == pytest.approx(1.0)
    assert vm["decided_count"] == 0

    iso_vm = report["stage2_isolated"]["verdict_metrics"]
    assert iso_vm["total"] == 4
    assert iso_vm["abstention_count"] == 4
    assert iso_vm["abstention_rate"] == pytest.approx(1.0)


def test_max_topics_scopes_llm_only_and_stage2_isolated_ci_and_safe_checkpoint_resume(
    tmp_path: Path,
):
    assert DEFAULT_STAGE2_ISOLATED_SIZE == 150

    cache = LLMDiskCache(cache_dir=tmp_path / "llm_cache")
    responses_v1 = {
        "58-year-old female with Stage IV": [
            _valid_item("NCT00000001", "Eligible"),
            _valid_item("NCT00000002", "Possibly Eligible"),
            _valid_item("NCT00000003", "Not Eligible"),
            _valid_item("NCT00000004", "Not Eligible"),
        ],
        "47-year-old female with metastatic": [
            _valid_item("NCT00000005", "Eligible"),
            _valid_item("NCT00000006", "Not Eligible"),
            _valid_item("NCT00000002", "Not Eligible"),
        ],
    }

    out_path = tmp_path / "results.json"
    ckpt_path = tmp_path / "results.checkpoint.jsonl"

    failing_provider = _FakeProvider(
        responses_by_substr=responses_v1,
        model_name="fake-model-v1",
        fail_on_substr="47-year-old",
        cache=cache,
        rpm_limit=0.0,
        max_retries=0,
    )
    with pytest.raises(RuntimeError, match="Daily quota exceeded"):
        run_evaluation(
            dataset_name="tiny_fixture",
            configs=["bm25"],
            split_path=tmp_path / "split.json",
            cache_dir=tmp_path / "emb_cache",
            run_threshold_sweep=False,
            with_llm=True,
            max_topics=2,
            llm_provider=failing_provider,
            stage2_isolated_size=4,
            output_path=out_path,
            checkpoint_path=ckpt_path,
        )

    assert ckpt_path.exists()
    partial_json = json.loads(out_path.read_text(encoding="utf-8"))
    assert partial_json["partial"] is True

    # Resume with SAME model_name="fake-model-v1": topic "1" must reuse checkpoint entries (0 live calls)
    resumed_same_model = _FakeProvider(
        responses_by_substr=responses_v1,
        model_name="fake-model-v1",
        cache=cache,
        rpm_limit=0.0,
    )
    report_same = run_evaluation(
        dataset_name="tiny_fixture",
        configs=["bm25"],
        split_path=tmp_path / "split.json",
        cache_dir=tmp_path / "emb_cache",
        run_threshold_sweep=False,
        with_llm=True,
        max_topics=1,  # applies ONLY to LLM runs; retrieval-only runs all 2 test topics
        llm_provider=resumed_same_model,
        stage2_isolated_size=4,
        output_path=out_path,
        checkpoint_path=ckpt_path,
    )

    assert report_same["partial"] is False
    assert report_same["num_test_topics_evaluated"] == 2
    assert report_same["num_llm_topics_evaluated"] == 1
    assert report_same["runs"][0]["topics_evaluated"] == 2
    assert report_same["runs"][1]["topics_evaluated"] == 1
    assert report_same["runs"][1]["llm_usage"]["resumed_from_checkpoint"] == 4
    assert report_same["runs"][1]["llm_usage"]["live_calls"] == 0

    iso = report_same["stage2_isolated"]
    assert iso["mode"] == "stage2_isolated"
    assert "class-balanced" in iso["note"]
    assert iso["sample_size_evaluated"] == 4
    assert "ci_95" in iso["verdict_metrics"]
    assert "accuracy" in iso["verdict_metrics"]["ci_95"]
    assert "macro_f1" in iso["verdict_metrics"]["ci_95"]
    assert "per_class_recall" in iso["verdict_metrics"]["ci_95"]

    # Now change model_name="fake-model-v2" with the SAME checkpoint -> old entries MUST be ignored & recomputed
    resumed_new_model = _FakeProvider(
        responses_by_substr=responses_v1,
        model_name="fake-model-v2",
        cache=cache,
        rpm_limit=0.0,
    )
    report_new_model = run_evaluation(
        dataset_name="tiny_fixture",
        configs=["bm25"],
        split_path=tmp_path / "split.json",
        cache_dir=tmp_path / "emb_cache",
        run_threshold_sweep=False,
        with_llm=True,
        max_topics=1,
        llm_provider=resumed_new_model,
        stage2_isolated_size=4,
        output_path=out_path,
        checkpoint_path=ckpt_path,
    )
    assert report_new_model["runs"][1]["llm_usage"]["resumed_from_checkpoint"] == 0
    assert report_new_model["runs"][1]["llm_usage"]["live_calls"] == 1
    assert report_new_model["stage2_isolated"]["llm_usage"]["resumed_from_checkpoint"] == 0
    assert report_new_model["stage2_isolated"]["llm_usage"]["live_calls"] == 4

    # Also test prompt change: mutate topic text in a temp dataset copy while keeping fake-model-v1 & checkpoint
    mutated_dir = tmp_path / "mutated_fixture"
    (mutated_dir / "trials").mkdir(parents=True)
    src_fixture = Path("evaluation/fixtures/benchmark_tiny")
    (mutated_dir / "qrels.txt").write_text((src_fixture / "qrels.txt").read_text(encoding="utf-8"), encoding="utf-8")
    for xml_f in (src_fixture / "trials").glob("*.xml"):
        (mutated_dir / "trials" / xml_f.name).write_text(xml_f.read_text(encoding="utf-8"), encoding="utf-8")
    orig_topics = (src_fixture / "topics.xml").read_text(encoding="utf-8")
    (mutated_dir / "topics.xml").write_text(
        orig_topics.replace("58-year-old female", "59-year-old female"),
        encoding="utf-8",
    )

    prompt_changed_provider = _FakeProvider(
        responses_by_substr={
            "59-year-old female with Stage IV": responses_v1["58-year-old female with Stage IV"],
        },
        model_name="fake-model-v1",
        cache=cache,
        rpm_limit=0.0,
    )
    report_prompt_changed = run_evaluation(
        dataset_name="tiny_fixture",
        data_dir=mutated_dir,
        configs=["bm25"],
        split_path=tmp_path / "split.json",
        cache_dir=tmp_path / "emb_cache",
        run_threshold_sweep=False,
        with_llm=True,
        max_topics=1,
        llm_provider=prompt_changed_provider,
        stage2_isolated_size=0,
        output_path=out_path,
        checkpoint_path=ckpt_path,
    )
    assert report_prompt_changed["runs"][1]["llm_usage"]["resumed_from_checkpoint"] == 0
    assert report_prompt_changed["runs"][1]["llm_usage"]["live_calls"] == 1


def test_retry_causes_recorded_in_stats_and_results_json(tmp_path: Path):
    """Per-cause retry counters (429, 5xx, timeout, transport) are tracked and serialized into results JSON."""
    import httpx

    class _SequenceRetryProvider(BaseLLMProvider):
        provider_name = "fake-retry"

        def __init__(self, cache: LLMDiskCache) -> None:
            super().__init__(
                model_name="fake-retry-v1",
                cache=cache,
                rpm_limit=0.0,
                max_retries=5,
                base_backoff_seconds=0.0,
                sleep_fn=lambda _s: None,
            )
            self._failures = [
                RuntimeError("429 RESOURCE_EXHAUSTED"),
                RuntimeError("503 Service Unavailable"),
                httpx.ReadTimeout("timed out"),
                httpx.ConnectError("connection reset"),
            ]

        def _invoke_live(
            self,
            prompt: str,
            response_schema: Any = None,
            temperature: float | None = None,
        ) -> tuple[str, int, int]:
            if self._failures:
                raise self._failures.pop(0)
            payload = [
                _valid_item("NCT00000001", "Eligible"),
                _valid_item("NCT00000002", "Not Eligible"),
                _valid_item("NCT00000003", "Not Eligible"),
                _valid_item("NCT00000004", "Not Eligible"),
            ]
            return json.dumps(payload), 100, 20

    cache = LLMDiskCache(cache_dir=tmp_path / "llm_cache")
    provider = _SequenceRetryProvider(cache=cache)
    out_path = tmp_path / "retry_results.json"

    report = run_evaluation(
        dataset_name="tiny_fixture",
        configs=["bm25"],
        split_path=tmp_path / "split.json",
        cache_dir=tmp_path / "emb_cache",
        run_threshold_sweep=False,
        with_llm=True,
        max_topics=1,
        llm_provider=provider,
        stage2_isolated_size=0,
        output_path=out_path,
    )

    expected_causes = {"429": 1, "5xx": 1, "timeout": 1, "transport": 1}
    assert provider.stats.retries == 4
    assert provider.stats.retries_by_cause == expected_causes

    saved = json.loads(out_path.read_text(encoding="utf-8"))
    assert saved["runs"][1]["llm_usage"]["retries"] == 4
    assert saved["runs"][1]["llm_usage"]["retries_by_cause"] == expected_causes
    assert saved["llm_usage_summary"]["retries"] == 4
    assert saved["llm_usage_summary"]["retries_by_cause"] == expected_causes
