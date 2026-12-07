from unittest.mock import Mock, patch

import pytest

from app.config.settings import settings
from app.exceptions.llm import (
    InvalidLLMResponseError,
)
from app.schemas.eligibility import (
    EligibilityResponse,
)
from app.schemas.trial_extraction import TrialExtraction
from app.services.llm_service import (
    LLMService,
    _LLMEligibilityItem,
    _LLMGroundedEligibilityItem,
    _sanitize_gemini_schema,
)


def make_service() -> LLMService:
    return LLMService.__new__(
        LLMService
    )


def valid_result(
    trial_id: str,
) -> dict:
    return {
        "eligibility": "Possibly Eligible",
        "confidence": 0.75,
        "trial_ids_evaluated": [
            trial_id
        ],
        "summary": (
            "Patient may meet eligibility criteria."
        ),
        "matched_inclusion": [],
        "failed_inclusion": [],
        "satisfied_exclusion": [],
        "triggered_exclusion": [],
        "missing_information": [
            "Additional laboratory information."
        ],
        "recommendation": (
            "Review additional clinical information."
        ),
        "matched_criteria": [],
        "failed_criteria": [],
        "reasoning": (
            "Available information is insufficient "
            "for a definitive eligibility decision."
        ),
    }


def test_evaluate_eligibility_returns_valid_result():
    service = make_service()

    trial_id = (
        "11111111-1111-1111-1111-111111111111"
    )

    service._generate_raw_json = Mock(
        return_value=[
            valid_result(trial_id)
        ]
    )

    results = service.evaluate_eligibility(
        prompt="Test prompt"
    )

    assert len(results) == 1

    assert isinstance(
        results[0],
        EligibilityResponse,
    )

    assert (
        results[0].trial_ids_evaluated
        == [trial_id]
    )
    service._generate_raw_json.assert_called_once_with(
        prompt="Test prompt",
        response_schema=list[_LLMEligibilityItem],
    )


def test_evaluate_eligibility_rejects_non_list_response():
    service = make_service()

    service._generate_raw_json = Mock(
        return_value={
            "eligibility": "Eligible"
        }
    )

    with pytest.raises(
        InvalidLLMResponseError,
        match="Expected a JSON array",
    ):
        service.evaluate_eligibility(
            prompt="Test prompt"
        )


def test_evaluate_eligibility_rejects_empty_list():
    service = make_service()

    service._generate_raw_json = Mock(
        return_value=[]
    )

    with pytest.raises(
        InvalidLLMResponseError,
        match="no eligibility evaluations",
    ):
        service.evaluate_eligibility(
            prompt="Test prompt"
        )


def test_evaluate_eligibility_rejects_non_object_item():
    service = make_service()

    service._generate_raw_json = Mock(
        return_value=[
            "invalid result"
        ]
    )

    with pytest.raises(
        InvalidLLMResponseError,
        match="invalid eligibility result",
    ):
        service.evaluate_eligibility(
            prompt="Test prompt"
        )


def test_evaluate_eligibility_rejects_multiple_trial_ids():
    service = make_service()

    result = valid_result(
        "11111111-1111-1111-1111-111111111111"
    )

    result["trial_ids_evaluated"] = [
        "11111111-1111-1111-1111-111111111111",
        "22222222-2222-2222-2222-222222222222",
    ]

    service._generate_raw_json = Mock(
        return_value=[result]
    )

    with pytest.raises(
        InvalidLLMResponseError,
        match="exactly one clinical trial",
    ):
        service.evaluate_eligibility(
            prompt="Test prompt"
        )


def test_evaluate_eligibility_rejects_invalid_schema():
    service = make_service()

    invalid_result = {
        "eligibility": "Possibly Eligible",
        "confidence": 2.0,
        "trial_ids_evaluated": [
            "11111111-1111-1111-1111-111111111111"
        ],
        "reasoning": "Invalid confidence score.",
    }

    service._generate_raw_json = Mock(
        return_value=[
            invalid_result
        ]
    )

    with pytest.raises(
        InvalidLLMResponseError,
        match="invalid eligibility result",
    ):
        service.evaluate_eligibility(
            prompt="Test prompt"
        )


def test_evaluate_eligibility_retries_once_then_succeeds_on_oversize_reasoning():
    from app.metrics.metrics import LLM_OVERSIZE_FALLBACKS

    service = make_service()
    trial_id = "11111111-1111-1111-1111-111111111111"

    oversize = valid_result(trial_id)
    oversize["reasoning"] = "x" * 13707
    clean = valid_result(trial_id)
    clean["eligibility"] = "Eligible"
    clean["confidence"] = 0.92

    before_counter = LLM_OVERSIZE_FALLBACKS._value.get()
    service._generate_raw_json = Mock(side_effect=[[oversize], [clean]])

    results = service.evaluate_eligibility(prompt="Test prompt")

    assert service._generate_raw_json.call_count == 2
    assert len(results) == 1
    assert results[0].eligibility.value == "Eligible"
    assert results[0].confidence == pytest.approx(0.92)
    assert LLM_OVERSIZE_FALLBACKS._value.get() == before_counter


def test_evaluate_eligibility_falls_back_to_possibly_eligible_and_counts_on_repeat_oversize_reasoning():
    from app.metrics.metrics import LLM_OVERSIZE_FALLBACKS

    service = make_service()
    trial_id = "11111111-1111-1111-1111-111111111111"

    oversize = valid_result(trial_id)
    oversize["eligibility"] = "Eligible"
    oversize["confidence"] = 0.85
    oversize["reasoning"] = "x" * 13707

    before_counter = LLM_OVERSIZE_FALLBACKS._value.get()
    service._generate_raw_json = Mock(side_effect=[[oversize], [oversize]])

    results = service.evaluate_eligibility(prompt="Test prompt")

    assert service._generate_raw_json.call_count == 2
    assert len(results) == 1
    assert results[0].eligibility.value == "Possibly Eligible"
    assert results[0].confidence == 0.0
    assert results[0].trial_ids_evaluated == [trial_id]
    assert "max_length" in results[0].reasoning
    assert "13707" in results[0].reasoning
    assert len(results[0].reasoning) <= 3000
    assert LLM_OVERSIZE_FALLBACKS._value.get() == before_counter + 1


def test_evaluate_eligibility_still_raises_when_oversize_accompanies_other_validation_error():
    from app.metrics.metrics import LLM_OVERSIZE_FALLBACKS

    service = make_service()
    trial_id = "11111111-1111-1111-1111-111111111111"

    bad = valid_result(trial_id)
    bad["confidence"] = 2.0
    bad["reasoning"] = "x" * 13707

    before_counter = LLM_OVERSIZE_FALLBACKS._value.get()
    service._generate_raw_json = Mock(return_value=[bad])

    with pytest.raises(InvalidLLMResponseError, match="invalid eligibility result"):
        service.evaluate_eligibility(prompt="Test prompt")

    assert service._generate_raw_json.call_count == 1
    assert LLM_OVERSIZE_FALLBACKS._value.get() == before_counter


def test_trial_extraction_does_not_pass_optional_response_schema():
    service = make_service()
    service._generate_raw_json = Mock(return_value={"title": "Test trial"})

    result = service._generate_json("Test prompt", TrialExtraction)

    assert result.title == "Test trial"
    service._generate_raw_json.assert_called_once_with(prompt="Test prompt")


def test_evaluate_eligibility_uses_grounded_schema_when_enabled():
    service = make_service()
    trial_id = "11111111-1111-1111-1111-111111111111"
    service._generate_raw_json = Mock(return_value=[valid_result(trial_id)])

    with patch.object(settings, "EVIDENCE_GROUNDING_PROMPT_ENABLED", True):
        results = service.evaluate_eligibility(prompt="Grounded prompt")

    assert len(results) == 1
    service._generate_raw_json.assert_called_once_with(
        prompt="Grounded prompt",
        response_schema=list[_LLMGroundedEligibilityItem],
    )
    sanitized = _sanitize_gemini_schema(list[_LLMGroundedEligibilityItem])
    assert sanitized["type"] == "array"
    assert "criterion_verdicts" in sanitized["items"]["properties"]
    assert "$defs" not in str(sanitized)
    assert "additionalProperties" not in str(sanitized)


@pytest.mark.parametrize(
    "scalar_id",
    [
        "11111111-1111-1111-1111-111111111111",
        "  NCT02484404  ",
        "trial_alpha-01",
    ],
)
def test_evaluate_eligibility_normalizes_valid_singleton_scalar_trial_id(scalar_id):
    service = make_service()
    payload = valid_result(scalar_id.strip())
    payload["trial_ids_evaluated"] = scalar_id
    service._generate_raw_json = Mock(return_value=[payload])

    results = service.evaluate_eligibility(prompt="Scalar prompt")

    assert len(results) == 1
    assert results[0].trial_ids_evaluated == [scalar_id.strip()]


def test_evaluate_eligibility_preserves_valid_multi_trial_list():
    service = make_service()
    tid1 = "11111111-1111-1111-1111-111111111111"
    tid2 = "22222222-2222-2222-2222-222222222222"
    service._generate_raw_json = Mock(
        return_value=[valid_result(tid1), valid_result(tid2)]
    )

    results = service.evaluate_eligibility(prompt="Multi prompt")

    assert [r.trial_ids_evaluated for r in results] == [[tid1], [tid2]]


@pytest.mark.parametrize(
    "bad_trial_ids",
    [
        "",
        "   ",
        "11111111-1111-1111-1111-111111111111, 22222222-2222-2222-2222-222222222222",
        "id1 id2",
        '["11111111-1111-1111-1111-111111111111"]',
        "null",
        "None",
        "N/A",
        None,
        123,
        1.5,
        True,
        {"id": "11111111-1111-1111-1111-111111111111"},
    ],
)
def test_evaluate_eligibility_rejects_invalid_scalar_and_type_trial_ids(bad_trial_ids):
    service = make_service()
    payload = valid_result("11111111-1111-1111-1111-111111111111")
    payload["trial_ids_evaluated"] = bad_trial_ids
    service._generate_raw_json = Mock(return_value=[payload])

    with pytest.raises(InvalidLLMResponseError, match="invalid eligibility result"):
        service.evaluate_eligibility(prompt="Bad trial_ids prompt")
