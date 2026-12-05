"""Provider-agnostic LLM interface (Gemini / Ollama) with disk cache and rate limiting."""

from __future__ import annotations

import abc
import hashlib
import json
import os
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import httpx
from pydantic import TypeAdapter

REPO_ROOT = Path(__file__).resolve().parents[2]
AI_SERVICE_DIR = REPO_ROOT / "services" / "ai-service"
if str(AI_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(AI_SERVICE_DIR))


def approx_token_count(text: str) -> int:
    """Estimate token count (~4 chars/token) when provider usage metadata is absent."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def hash_response_schema(response_schema: Any) -> str:
    """Compute a deterministic SHA-256 hash for a Pydantic/dict response schema."""
    if response_schema is None:
        return "none"
    if isinstance(response_schema, dict):
        schema_obj = response_schema
    else:
        schema_obj = TypeAdapter(response_schema).json_schema()
    canonical = json.dumps(schema_obj, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


@dataclass
class LLMCallResult:
    """Result of a single LLM call (live or served from disk cache)."""

    raw_text: str
    parsed_json: Any
    input_tokens: int
    output_tokens: int
    cache_hit: bool
    latency_ms: float


@dataclass
class LLMUsageStats:
    """Aggregated call, cache, and token usage statistics for a run."""

    provider: str
    model: str
    live_calls: int = 0
    cache_hits: int = 0
    total_requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    rate_limit_sleep_seconds: float = 0.0
    retries: int = 0
    retries_by_cause: dict[str, int] = field(
        default_factory=lambda: {"429": 0, "5xx": 0, "timeout": 0, "transport": 0}
    )
    errors: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "model": self.model,
            "live_calls": self.live_calls,
            "cache_hits": self.cache_hits,
            "total_requests": self.total_requests,
            "approx_input_tokens": self.input_tokens,
            "approx_output_tokens": self.output_tokens,
            "approx_total_tokens": self.total_tokens,
            "rate_limit_sleep_seconds": round(self.rate_limit_sleep_seconds, 3),
            "retries": self.retries,
            "retries_by_cause": dict(self.retries_by_cause),
            "errors": self.errors,
        }


class LLMDiskCache:
    """Deterministic on-disk JSON cache keyed on SHA-256(model + temperature + schema_hash + prompt)."""

    def __init__(self, cache_dir: str | Path | None = None) -> None:
        self.cache_dir = (
            Path(cache_dir)
            if cache_dir is not None
            else REPO_ROOT / "evaluation" / ".cache" / "llm"
        )
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def make_key(
        model_name: str,
        prompt: str,
        temperature: float = 0.0,
        response_schema: Any = None,
    ) -> str:
        schema_digest = hash_response_schema(response_schema)
        payload = (
            f"{model_name}\x00temp={float(temperature):.4f}\x00"
            f"schema={schema_digest}\x00{prompt}"
        ).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()

    def get(
        self,
        model_name: str,
        prompt: str,
        temperature: float = 0.0,
        response_schema: Any = None,
    ) -> dict[str, Any] | None:
        key = self.make_key(
            model_name=model_name,
            prompt=prompt,
            temperature=temperature,
            response_schema=response_schema,
        )
        path = self.cache_dir / f"{key}.json"
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def set(
        self,
        model_name: str,
        prompt: str,
        record: dict[str, Any],
        temperature: float = 0.0,
        response_schema: Any = None,
    ) -> None:
        key = self.make_key(
            model_name=model_name,
            prompt=prompt,
            temperature=temperature,
            response_schema=response_schema,
        )
        path = self.cache_dir / f"{key}.json"
        enriched = {
            **record,
            "temperature": float(temperature),
            "schema_hash": hash_response_schema(response_schema),
        }
        path.write_text(json.dumps(enriched, indent=2), encoding="utf-8")


class BaseLLMProvider(abc.ABC):
    """Abstract provider interface for Gemini, Ollama, or deterministic test providers."""

    provider_name: str
    model_name: str

    def __init__(
        self,
        model_name: str,
        cache: LLMDiskCache | None = None,
        temperature: float = 0.0,
        rpm_limit: float = 10.0,
        max_retries: int = 5,
        base_backoff_seconds: float = 2.0,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self.model_name = model_name
        self.cache = cache or LLMDiskCache()
        self.temperature = float(temperature)
        self.min_interval = (60.0 / rpm_limit) if rpm_limit > 0 else 0.0
        self.max_retries = max_retries
        self.base_backoff_seconds = base_backoff_seconds
        self.sleep_fn = sleep_fn
        self.clock_fn = clock_fn
        self._last_call_ts: float | None = None
        self.stats = LLMUsageStats(provider=self.provider_name, model=self.model_name)

    def reset_stats(self) -> None:
        self.stats = LLMUsageStats(provider=self.provider_name, model=self.model_name)

    @abc.abstractmethod
    def _invoke_live(
        self,
        prompt: str,
        response_schema: Any = None,
        temperature: float = 0.0,
    ) -> tuple[str, int, int]:
        """Execute a live provider request and return (raw_text, input_tokens, output_tokens)."""

    @staticmethod
    def _classify_retry_cause(exc: Exception) -> str | None:
        msg = str(exc).lower()
        if any(m in msg for m in ("429", "rate limit", "resource_exhausted")):
            return "429"
        if any(m in msg for m in ("500", "502", "503", "504", "5xx")):
            return "5xx"
        if isinstance(exc, (httpx.TimeoutException, TimeoutError)) or any(
            m in msg for m in ("timeout", "timed out")
        ):
            return "timeout"
        if isinstance(exc, httpx.TransportError) or "temporarily" in msg:
            return "transport"
        return None

    @classmethod
    def _is_retryable(cls, exc: Exception) -> bool:
        return cls._classify_retry_cause(exc) is not None

    def _respect_rate_limit(self) -> None:
        if self.min_interval <= 0 or self._last_call_ts is None:
            return
        elapsed = self.clock_fn() - self._last_call_ts
        remaining = self.min_interval - elapsed
        if remaining > 0:
            self.sleep_fn(remaining)
            self.stats.rate_limit_sleep_seconds += remaining

    def generate_json(
        self,
        prompt: str,
        response_schema: Any = None,
        temperature: float | None = None,
    ) -> LLMCallResult:
        """Return parsed JSON for prompt, checking disk cache before making any live call."""
        effective_temp = self.temperature if temperature is None else float(temperature)
        self.stats.total_requests += 1
        cache_model_id = f"{self.provider_name}:{self.model_name}"
        cached = self.cache.get(
            model_name=cache_model_id,
            prompt=prompt,
            temperature=effective_temp,
            response_schema=response_schema,
        )
        if cached is not None:
            self.stats.cache_hits += 1
            in_tok = int(cached.get("input_tokens", approx_token_count(prompt)))
            out_tok = int(cached.get("output_tokens", approx_token_count(cached.get("raw_text", ""))))
            self.stats.input_tokens += in_tok
            self.stats.output_tokens += out_tok
            self.stats.total_tokens += in_tok + out_tok
            return LLMCallResult(
                raw_text=cached["raw_text"],
                parsed_json=cached["parsed_json"],
                input_tokens=in_tok,
                output_tokens=out_tok,
                cache_hit=True,
                latency_ms=0.0,
            )

        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            self._respect_rate_limit()
            t0 = self.clock_fn()
            try:
                raw_text, in_tok, out_tok = self._invoke_live(
                    prompt,
                    response_schema=response_schema,
                    temperature=effective_temp,
                )
                self._last_call_ts = self.clock_fn()
                latency_ms = (self._last_call_ts - t0) * 1000.0
                parsed_json = json.loads(raw_text)

                in_tok = in_tok or approx_token_count(prompt)
                out_tok = out_tok or approx_token_count(raw_text)

                self.stats.live_calls += 1
                self.stats.input_tokens += in_tok
                self.stats.output_tokens += out_tok
                self.stats.total_tokens += in_tok + out_tok

                self.cache.set(
                    model_name=cache_model_id,
                    prompt=prompt,
                    temperature=effective_temp,
                    response_schema=response_schema,
                    record={
                        "provider": self.provider_name,
                        "model": self.model_name,
                        "raw_text": raw_text,
                        "parsed_json": parsed_json,
                        "input_tokens": in_tok,
                        "output_tokens": out_tok,
                    },
                )
                return LLMCallResult(
                    raw_text=raw_text,
                    parsed_json=parsed_json,
                    input_tokens=in_tok,
                    output_tokens=out_tok,
                    cache_hit=False,
                    latency_ms=round(latency_ms, 2),
                )
            except Exception as exc:
                self._last_call_ts = self.clock_fn()
                last_exc = exc
                cause = self._classify_retry_cause(exc)
                if attempt < self.max_retries and cause is not None:
                    backoff = self.base_backoff_seconds * (2**attempt)
                    self.stats.retries += 1
                    self.stats.retries_by_cause[cause] = (
                        self.stats.retries_by_cause.get(cause, 0) + 1
                    )
                    self.stats.rate_limit_sleep_seconds += backoff
                    self.sleep_fn(backoff)
                    continue
                self.stats.errors += 1
                raise

        raise RuntimeError(f"LLM invocation failed after retries: {last_exc}")


class GeminiProvider(BaseLLMProvider):
    """Google Gemini provider using google-genai structured JSON output."""

    provider_name = "gemini"

    def __init__(
        self,
        model_name: str | None = None,
        api_key: str | None = None,
        cache: LLMDiskCache | None = None,
        temperature: float = 0.0,
        rpm_limit: float = 10.0,
        timeout_seconds: int = 60,
        **kwargs: Any,
    ) -> None:
        from app.config.settings import settings

        resolved_model = model_name or os.getenv("EVAL_LLM_MODEL") or settings.LLM_MODEL
        self.api_key = api_key or os.getenv("GOOGLE_API_KEY") or settings.GOOGLE_API_KEY
        self.timeout_seconds = timeout_seconds
        self._client = None
        super().__init__(
            model_name=resolved_model,
            cache=cache,
            temperature=temperature,
            rpm_limit=rpm_limit,
            **kwargs,
        )

    def _get_client(self) -> Any:
        if self._client is None:
            if not self.api_key:
                raise RuntimeError(
                    "GOOGLE_API_KEY is required for Gemini evaluation. "
                    "Set GOOGLE_API_KEY or switch provider via EVAL_LLM_PROVIDER=ollama."
                )
            from google import genai
            from google.genai.types import HttpOptions

            self._client = genai.Client(
                api_key=self.api_key,
                http_options=HttpOptions(api_version="v1beta"),
            )
        return self._client

    def _invoke_live(
        self,
        prompt: str,
        response_schema: Any = None,
        temperature: float = 0.0,
    ) -> tuple[str, int, int]:
        from google.genai.types import GenerateContentConfig, HttpOptions
        from app.services.llm_service import _sanitize_gemini_schema

        client = self._get_client()
        config_kwargs: dict[str, Any] = {
            "temperature": temperature,
            "response_mime_type": "application/json",
            "http_options": HttpOptions(timeout=self.timeout_seconds * 1000),
        }
        if response_schema is not None:
            config_kwargs["response_schema"] = _sanitize_gemini_schema(response_schema)

        response = client.models.generate_content(
            model=self.model_name,
            contents=prompt,
            config=GenerateContentConfig(**config_kwargs),
        )
        raw_text = (getattr(response, "text", None) or "").strip()
        if not raw_text:
            raise ValueError("Gemini returned empty response text.")

        usage = getattr(response, "usage_metadata", None)
        in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
        out_tok = int(getattr(usage, "candidates_token_count", 0) or 0)
        return raw_text, in_tok, out_tok


class OllamaProvider(BaseLLMProvider):
    """Local Ollama HTTP provider using /api/generate with JSON format."""

    provider_name = "ollama"

    def __init__(
        self,
        model_name: str | None = None,
        base_url: str | None = None,
        cache: LLMDiskCache | None = None,
        temperature: float = 0.0,
        rpm_limit: float = 0.0,
        timeout_seconds: int = 120,
        **kwargs: Any,
    ) -> None:
        resolved_model = (
            model_name
            or os.getenv("OLLAMA_MODEL")
            or os.getenv("EVAL_LLM_MODEL")
            or "llama3.1"
        )
        self.base_url = (base_url or os.getenv("OLLAMA_BASE_URL") or "http://localhost:11434").rstrip("/")
        self.timeout_seconds = timeout_seconds
        super().__init__(
            model_name=resolved_model,
            cache=cache,
            temperature=temperature,
            rpm_limit=rpm_limit,
            **kwargs,
        )

    def _invoke_live(
        self,
        prompt: str,
        response_schema: Any = None,
        temperature: float = 0.0,
    ) -> tuple[str, int, int]:
        payload: dict[str, Any] = {
            "model": self.model_name,
            "prompt": prompt,
            "format": "json",
            "stream": False,
            "options": {"temperature": temperature},
        }
        with httpx.Client(timeout=self.timeout_seconds) as client:
            resp = client.post(f"{self.base_url}/api/generate", json=payload)
            resp.raise_for_status()
            data = resp.json()

        raw_text = (data.get("response") or "").strip()
        if not raw_text:
            raise ValueError("Ollama returned empty response.")
        in_tok = int(data.get("prompt_eval_count") or 0)
        out_tok = int(data.get("eval_count") or 0)
        return raw_text, in_tok, out_tok


def create_llm_provider(
    provider: str | None = None,
    model_name: str | None = None,
    cache_dir: str | Path | None = None,
    rpm_limit: float | None = None,
    temperature: float = 0.0,
) -> BaseLLMProvider:
    """Factory creating Gemini or Ollama provider controlled by EVAL_LLM_PROVIDER env var."""
    chosen = (provider or os.getenv("EVAL_LLM_PROVIDER") or "gemini").strip().lower()
    cache = LLMDiskCache(cache_dir=cache_dir)
    if rpm_limit is None:
        env_rpm = os.getenv("EVAL_LLM_RPM")
        rpm_limit = float(env_rpm) if env_rpm else (10.0 if chosen == "gemini" else 0.0)

    if chosen == "gemini":
        return GeminiProvider(
            model_name=model_name,
            cache=cache,
            temperature=temperature,
            rpm_limit=rpm_limit,
        )
    if chosen == "ollama":
        return OllamaProvider(
            model_name=model_name,
            cache=cache,
            temperature=temperature,
            rpm_limit=rpm_limit,
        )
    raise ValueError(f"Unsupported LLM provider '{chosen}'. Use 'gemini' or 'ollama'.")
