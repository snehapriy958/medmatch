import json
import logging
import re
from typing import Any, TypeVar

import httpx
from google.genai.errors import APIError, ClientError, ServerError
from google.genai.types import GenerateContentConfig, HttpOptions
from pydantic import BaseModel, TypeAdapter, ValidationError
from tenacity import (
    before_log,
    before_sleep_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config.llm import get_llm
from app.config.settings import settings
from app.metrics.metrics import LLM_OVERSIZE_FALLBACKS
from app.exceptions.llm import (
    EmptyLLMResponseError,
    InvalidLLMResponseError,
    LLMCommunicationError,
    LLMConfigurationError,
    LLMRateLimitError,
    LLMServiceUnavailableError,
    LLMTimeoutError,
)
from app.prompts.trial_extraction_prompt import TRIAL_EXTRACTION_PROMPT
from app.schemas.eligibility import EligibilityResponse, EligibilityStatus
from app.schemas.trial_extraction import TrialExtraction


T = TypeVar("T", bound=BaseModel)

logger = logging.getLogger(__name__)


class _OversizeStringValidationError(InvalidLLMResponseError):
    """Internal signal that validation failed solely due to string_too_long."""


def _sanitize_gemini_schema(response_schema: Any) -> Any:
    """Convert Pydantic models/aliases into a Gemini-compatible JSON Schema dict.

    Gemini rejects ``additionalProperties`` and ``$defs`` emitted by Pydantic
    models configured with ``extra="forbid"``.
    """
    if response_schema is None:
        return None

    raw_schema = (
        response_schema
        if isinstance(response_schema, dict)
        else TypeAdapter(response_schema).json_schema()
    )

    if not isinstance(raw_schema, dict):
        return response_schema

    defs = raw_schema.get("$defs", {})

    def _clean(node: Any) -> Any:
        if isinstance(node, dict):
            ref = node.get("$ref")
            if isinstance(ref, str) and ref.startswith("#/$defs/"):
                ref_name = ref.split("#/$defs/", 1)[1]
                if ref_name in defs:
                    merged = dict(defs[ref_name])
                    for key, value in node.items():
                        if key != "$ref":
                            merged[key] = value
                    return _clean(merged)
            return {
                key: _clean(value)
                for key, value in node.items()
                if key not in ("additionalProperties", "$defs", "$schema")
            }
        if isinstance(node, list):
            return [_clean(item) for item in node]
        return node

    return _clean(raw_schema)


class _LLMCriterionVerdict(BaseModel):
    criterion: str
    verdict: str
    evidence_quote: str = ""


class _LLMEligibilityItem(BaseModel):
    eligibility: EligibilityStatus
    confidence: float
    trial_ids_evaluated: list[str]
    summary: str = ""
    matched_inclusion: list[str] = []
    failed_inclusion: list[str] = []
    satisfied_exclusion: list[str] = []
    triggered_exclusion: list[str] = []
    missing_information: list[str] = []
    recommendation: str = ""
    matched_criteria: list[str] = []
    failed_criteria: list[str] = []
    reasoning: str


class _LLMGroundedEligibilityItem(_LLMEligibilityItem):
    criterion_verdicts: list[_LLMCriterionVerdict] = []


_SINGLETON_TRIAL_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
_INVALID_SCALAR_TRIAL_IDS = frozenset({"null", "none", "n/a", "na", "undefined"})


class LLMService:
    """
    Service responsible for interacting with the Gemini model.

    All LLM operations are centralized here so that requests use
    consistent error classification, retry behavior, JSON parsing,
    structured validation, and logging.
    """

    def __init__(self, client: Any = None) -> None:
        self._client = client

    @property
    def client(self) -> Any:
        """Lazily obtain the Gemini client only when an LLM operation executes."""
        client = getattr(self, "_client", None)
        if client is None:
            client = get_llm()
            self._client = client
        return client

    @client.setter
    def client(self, value: Any) -> None:
        self._client = value

    @staticmethod
    def _classify_llm_error(
        exc: Exception,
    ) -> LLMCommunicationError | LLMConfigurationError:
        """
        Convert provider exceptions into application-specific errors.

        Communication errors are transient and may be retried.
        Configuration/client errors are treated as permanent.
        """

        if isinstance(exc, TimeoutError):
            return LLMTimeoutError(
                str(exc)
            )

        if isinstance(exc, httpx.TimeoutException):
            return LLMTimeoutError(
                str(exc)
            )

        if isinstance(exc, httpx.HTTPError):
            return LLMCommunicationError(
                str(exc)
            )

        if isinstance(exc, ServerError):
            status_code = getattr(
                exc,
                "code",
                None,
            )

            if status_code == 503:
                return LLMServiceUnavailableError(
                    str(exc)
                )

            return LLMCommunicationError(
                str(exc)
            )

        if isinstance(exc, ClientError):
            status_code = getattr(
                exc,
                "code",
                None,
            )

            if status_code == 429:
                return LLMRateLimitError(
                    str(exc)
                )

            return LLMConfigurationError(
                str(exc)
            )

        if isinstance(exc, APIError):
            status_code = getattr(
                exc,
                "code",
                None,
            )

            if status_code == 429:
                return LLMRateLimitError(
                    str(exc)
                )

            if status_code == 503:
                return LLMServiceUnavailableError(
                    str(exc)
                )

            if (
                status_code is not None
                and status_code >= 500
            ):
                return LLMCommunicationError(
                    str(exc)
                )

            return LLMConfigurationError(
                str(exc)
            )

        return LLMCommunicationError(
            str(exc)
        )

    @staticmethod
    def _extract_response_text(
        response: Any,
    ) -> str:
        """
        Safely extract text from a Gemini response.

        Raises EmptyLLMResponseError if no usable response text exists.
        """

        response_text = getattr(
            response,
            "text",
            None,
        )

        if response_text is None:
            logger.error(
                "LLM response did not contain a text attribute."
            )

            raise EmptyLLMResponseError(
                "LLM response did not contain text."
            )

        if not isinstance(
            response_text,
            str,
        ):
            response_text = str(
                response_text
            )

        response_text = response_text.strip()

        if not response_text:
            logger.error(
                "LLM returned an empty response."
            )

            raise EmptyLLMResponseError(
                "LLM returned an empty response."
            )

        return response_text

    @retry(
        retry=retry_if_exception_type(
            (
                LLMCommunicationError,
                EmptyLLMResponseError,
                InvalidLLMResponseError,
            )
        ),
        wait=wait_exponential(
            multiplier=1,
            min=1,
            max=8,
        ),
        stop=stop_after_attempt(3),
        before=before_log(
            logger,
            logging.INFO,
        ),
        before_sleep=before_sleep_log(
            logger,
            logging.WARNING,
        ),
        reraise=True,
    )
    def _generate_raw_json(
        self,
        prompt: str,
        response_schema: Any = None,
    ) -> Any:
        """
        Call Gemini and parse its response as JSON.

        Retries:
        - transient communication failures
        - empty responses
        - malformed JSON responses

        Permanent configuration failures are not retried.
        """

        try:
            client = self.client
        except (RuntimeError, LLMConfigurationError) as exc:
            logger.error(
                "LLM client is not configured. error=%s",
                exc,
            )
            raise LLMConfigurationError(str(exc)) from exc

        try:
            config_kwargs: dict[str, Any] = {
                "temperature": 0.0,
                "response_mime_type": "application/json",
                "http_options": HttpOptions(
                    api_version="v1beta",
                    timeout=settings.LLM_TIMEOUT_SECONDS * 1000,
                ),
            }
            if response_schema is not None:
                config_kwargs["response_schema"] = _sanitize_gemini_schema(
                    response_schema
                )

            response = client.models.generate_content(
                model=settings.LLM_MODEL,
                contents=prompt,
                config=GenerateContentConfig(**config_kwargs),
            )

        except Exception as exc:
            classified_error = self._classify_llm_error(
                exc
            )

            logger.exception(
                "Gemini request failed. "
                "error_type=%s error=%s",
                classified_error.__class__.__name__,
                exc,
            )

            raise classified_error from exc

        response_text = self._extract_response_text(
            response
        )

        logger.info(
            "Gemini returned a response. "
            "response_length=%d",
            len(
                response_text
            ),
        )

        try:
            parsed_response = json.loads(
                response_text
            )

        except json.JSONDecodeError as exc:
            logger.error(
                "LLM returned invalid JSON. "
                "response_preview=%r",
                response_text[:500],
            )

            raise InvalidLLMResponseError(
                "LLM returned invalid JSON."
            ) from exc

        logger.info(
            "Gemini response was successfully parsed as JSON."
        )

        return parsed_response

    @retry(
        retry=retry_if_exception_type(
            (
                EmptyLLMResponseError,
                InvalidLLMResponseError,
                LLMCommunicationError,
            )
        ),
        wait=wait_exponential(
            multiplier=1,
            min=1,
            max=8,
        ),
        stop=stop_after_attempt(3),
        before=before_log(
            logger,
            logging.INFO,
        ),
        before_sleep=before_sleep_log(
            logger,
            logging.WARNING,
        ),
        reraise=True,
    )
    def _generate_json(
        self,
        prompt: str,
        response_model: type[T],
    ) -> T:
        """
        Generate structured JSON from Gemini and validate it against
        the supplied Pydantic model.
        """

        data = self._generate_raw_json(
            prompt=prompt,
        )

        try:
            validated_response = (
                response_model.model_validate(
                    data
                )
            )

        except ValidationError as exc:
            logger.error(
                "LLM response validation failed. "
                "response_model=%s validation_errors=%s",
                response_model.__name__,
                exc.errors(),
            )

            raise InvalidLLMResponseError(
                "LLM returned an invalid structured response."
            ) from exc

        logger.info(
            "LLM structured response validated successfully. "
            "response_model=%s",
            response_model.__name__,
        )

        return validated_response

    def extract_trial_information(
        self,
        text: str,
    ) -> TrialExtraction:
        """
        Extract structured trial information from cleaned PDF text.
        """

        if not text or not text.strip():
            logger.error(
                "Trial extraction received empty source text."
            )

            raise ValueError(
                "Trial extraction requires non-empty text."
            )

        logger.info(
            "Starting clinical trial extraction. "
            "text_length=%d",
            len(
                text
            ),
        )

        prompt = TRIAL_EXTRACTION_PROMPT.format(
            text=text,
        )

        extraction = self._generate_json(
            prompt=prompt,
            response_model=TrialExtraction,
        )

        logger.info(
            "Clinical trial extraction completed successfully."
        )

        return extraction

    @staticmethod
    def _normalize_trial_ids_evaluated(value: Any) -> Any:
        """Coerce an unambiguous singleton string trial ID to a 1-element list.

        Gemini occasionally returns a bare scalar identifier string instead of
        a 1-element JSON array. Reject blank, multi-ID, whitespace-containing,
        placeholder, or non-string scalar values so strict Pydantic validation
        fails closed.
        """
        if not isinstance(value, str):
            return value
        trimmed = value.strip()
        if (
            not trimmed
            or trimmed.lower() in _INVALID_SCALAR_TRIAL_IDS
            or not _SINGLETON_TRIAL_ID_RE.fullmatch(trimmed)
        ):
            return value
        return [trimmed]

    @staticmethod
    def _normalize_eligibility_item(item: dict[str, Any]) -> dict[str, Any]:
        """Map known LLM alias keys, normalize singleton scalar IDs, and drop extra fields."""
        normalized = dict(item)
        if "eligibility" not in normalized and "eligibility_decision" in normalized:
            normalized["eligibility"] = normalized["eligibility_decision"]
        if "trial_ids_evaluated" in normalized:
            normalized["trial_ids_evaluated"] = LLMService._normalize_trial_ids_evaluated(
                normalized["trial_ids_evaluated"]
            )
        allowed_fields = set(EligibilityResponse.model_fields.keys())
        return {k: v for k, v in normalized.items() if k in allowed_fields}

    @staticmethod
    def _is_oversize_string_only_error(exc: ValidationError) -> bool:
        errors = exc.errors()
        return bool(errors) and all(err.get("type") == "string_too_long" for err in errors)

    @staticmethod
    def _build_oversize_fallback_result(
        normalized_item: dict[str, Any],
        exc: ValidationError,
    ) -> EligibilityResponse:
        trial_ids = normalized_item.get("trial_ids_evaluated")
        field_details = ", ".join(
            f"{'.'.join(str(p) for p in err.get('loc', ())) or 'field'} "
            f"({len(str(err.get('input', '')))} chars)"
            for err in exc.errors()
        )
        logger.warning(
            "Returning Possibly Eligible fallback abstention for trial=%s due to oversized LLM field(s): %s",
            trial_ids,
            field_details,
        )
        LLM_OVERSIZE_FALLBACKS.inc()
        return EligibilityResponse(
            eligibility=EligibilityStatus.POSSIBLY_ELIGIBLE,
            confidence=0.0,
            trial_ids_evaluated=trial_ids,
            summary="",
            missing_information=[
                "Manual clinical review required because the automated LLM output exceeded length limits."
            ],
            recommendation=(
                "Review trial eligibility manually; automated LLM output exceeded field length limits."
            ),
            reasoning=(
                f"Fallback abstention after retry: LLM response field(s) exceeded schema max_length "
                f"({field_details}). Manual clinical review required."
            )[:3000],
        )

    @staticmethod
    def _parse_eligibility_items(
        data: Any,
        *,
        allow_oversize_fallback: bool,
    ) -> list[EligibilityResponse]:
        """Validate raw JSON array output into EligibilityResponse items."""
        if not isinstance(data, list):
            logger.error(
                "Gemini eligibility response must be a JSON array. actual_type=%s",
                type(data).__name__,
            )
            raise InvalidLLMResponseError(
                "LLM returned an invalid eligibility response. "
                "Expected a JSON array containing one result per trial."
            )

        if not data:
            logger.error("Gemini returned an empty eligibility response array.")
            raise InvalidLLMResponseError("LLM returned no eligibility evaluations.")

        results: list[EligibilityResponse] = []
        oversize_exc: ValidationError | None = None

        for index, item in enumerate(data):
            if not isinstance(item, dict):
                logger.error(
                    "Eligibility result at index %d is not a JSON object. actual_type=%s",
                    index,
                    type(item).__name__,
                )
                raise InvalidLLMResponseError("LLM returned an invalid eligibility result.")

            try:
                normalized_item = LLMService._normalize_eligibility_item(item)
                result = EligibilityResponse.model_validate(normalized_item)
            except ValidationError as exc:
                logger.error(
                    "Eligibility result validation failed at index %d. errors=%s",
                    index,
                    exc.errors(),
                )
                trial_ids = normalized_item.get("trial_ids_evaluated")
                has_single_trial_id = (
                    isinstance(trial_ids, list)
                    and len(trial_ids) == 1
                    and isinstance(trial_ids[0], str)
                    and bool(trial_ids[0])
                )
                if LLMService._is_oversize_string_only_error(exc) and has_single_trial_id:
                    if allow_oversize_fallback:
                        results.append(LLMService._build_oversize_fallback_result(normalized_item, exc))
                        continue
                    oversize_exc = exc
                    continue

                raise InvalidLLMResponseError("LLM returned an invalid eligibility result.") from exc

            if len(result.trial_ids_evaluated) != 1:
                logger.error(
                    "Eligibility result at index %d contains %d trial IDs instead of exactly one.",
                    index,
                    len(result.trial_ids_evaluated),
                )
                raise InvalidLLMResponseError(
                    "Each eligibility result must correspond to exactly one clinical trial."
                )

            results.append(result)

        if oversize_exc is not None:
            raise _OversizeStringValidationError(
                "LLM returned an oversized string field in an eligibility result."
            ) from oversize_exc

        return results

    @staticmethod
    def parse_eligibility_results(
        data: Any,
    ) -> list[EligibilityResponse]:
        """Validate and normalize raw JSON array output into EligibilityResponse items."""
        return LLMService._parse_eligibility_items(
            data,
            allow_oversize_fallback=False,
        )

    def evaluate_eligibility(
        self,
        prompt: str,
    ) -> list[EligibilityResponse]:
        """
        Evaluate patient eligibility using Gemini.

        Gemini must return one independent eligibility result for
        each evaluated clinical trial. Uses a sanitized response_schema
        compatible with the Gemini SDK; if validation fails solely due
        to string_too_long, retries once and then falls back to
        Possibly Eligible (confidence 0.0) for the affected trial(s).
        """
        response_schema = (
            list[_LLMGroundedEligibilityItem]
            if settings.EVIDENCE_GROUNDING_PROMPT_ENABLED
            else list[_LLMEligibilityItem]
        )

        data = self._generate_raw_json(
            prompt=prompt,
            response_schema=response_schema,
        )

        try:
            results = self._parse_eligibility_items(
                data,
                allow_oversize_fallback=False,
            )
        except _OversizeStringValidationError:
            logger.warning(
                "Eligibility validation failed solely due to string_too_long; retrying LLM call once."
            )
            retry_data = self._generate_raw_json(
                prompt=prompt,
                response_schema=response_schema,
            )
            results = self._parse_eligibility_items(
                retry_data,
                allow_oversize_fallback=True,
            )

        logger.info(
            "Eligibility evaluation completed successfully. result_count=%d",
            len(results),
        )

        return results