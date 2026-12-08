from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.schemas.eligibility import (
    CriterionVerdict,
    EligibilityResponse,
    EligibilityStatus,
)
from app.metrics.metrics import EVIDENCE_DROPPED, EVIDENCE_GROUNDED
from app.services.matching_service import MatchingService


HOSPITAL_ID = uuid4()
USER_ID = uuid4()
TRIAL_ID_1 = uuid4()
TRIAL_ID_2 = uuid4()


def build_service():
    repository = Mock()
    trial_criteria_repository = Mock()
    hospital_repository = Mock()
    embedding_service = Mock()
    llm_service = Mock()
    audit_service = Mock()

    service = MatchingService(
        repository=repository,
        trial_criteria_repository=(
            trial_criteria_repository
        ),
        hospital_repository=(
            hospital_repository
        ),
        embedding_service=embedding_service,
        llm_service=llm_service,
        audit_service=audit_service,
    )
    cache = Mock()
    cache.get.return_value = None
    service.cache = cache

    return (
        service,
        repository,
        trial_criteria_repository,
        hospital_repository,
        embedding_service,
        llm_service,
        audit_service,
    )


def build_current_user():
    return {
        "sub": str(USER_ID),
        "email": "admin@test.com",
        "role": "ADMIN",
        "hospital_id": str(HOSPITAL_ID),
    }


def build_retrieved_criterion(
    trial_id,
    distance=0.1,
):
    return {
        "trial_id": trial_id,
        "distance": distance,
        "title": "Test Clinical Trial",
        "condition": "Type 2 Diabetes",
        "phase": "Phase 2",
        "status": "Recruiting",
        "brief_summary": "Test trial summary.",
    }


def build_complete_criterion(
    trial_id,
    criteria_type="Inclusion",
    description="Patient must have Type 2 Diabetes.",
):
    criterion = Mock()

    criterion.id = uuid4()
    criterion.trial_id = trial_id
    criterion.criteria_type = criteria_type
    criterion.description = description

    return criterion


def build_eligibility_result(
    trial_id,
    eligibility=EligibilityStatus.POSSIBLY_ELIGIBLE,
):
    return EligibilityResponse(
        eligibility=eligibility,
        confidence=0.8,
        trial_ids_evaluated=[
            str(trial_id)
        ],
        summary="Test eligibility evaluation.",
        matched_inclusion=[
            "Test inclusion criterion."
        ],
        failed_inclusion=[],
        satisfied_exclusion=[],
        triggered_exclusion=[],
        missing_information=[],
        recommendation="Review clinical details.",
        matched_criteria=[],
        failed_criteria=[],
        reasoning="Test reasoning.",
    )


def test_evaluate_eligibility_rejects_empty_patient_note():
    (
        service,
        _,
        _,
        _,
        _,
        _,
        _,
    ) = build_service()

    with pytest.raises(
        ValueError,
        match="Patient note cannot be empty.",
    ):
        service.evaluate_eligibility(
            patient_note="   ",
            hospital_id=HOSPITAL_ID,
            current_user=build_current_user(),
        )


def test_evaluate_eligibility_returns_safe_abstention_when_no_trials_retrieved(
    monkeypatch,
):
    (
        service,
        _,
        _,
        _,
        _,
        llm_service,
        _,
    ) = build_service()

    monkeypatch.setattr(
        service,
        "_retrieve_matching_criteria",
        Mock(return_value=[]),
    )

    response = service.evaluate_eligibility(
        patient_note=(
            "35-year-old patient with a wrist fracture "
            "following a sports injury."
        ),
        hospital_id=HOSPITAL_ID,
        current_user=build_current_user(),
    )

    assert len(response.results) == 1

    result = response.results[0]

    assert (
        result.eligibility
        == EligibilityStatus.POSSIBLY_ELIGIBLE
    )

    assert result.confidence == 0.0

    assert result.trial_ids_evaluated == []

    llm_service.evaluate_eligibility.assert_not_called()


def test_evaluate_eligibility_returns_valid_llm_results(
    monkeypatch,
):
    (
        service,
        _,
        _,
        _,
        _,
        llm_service,
        _,
    ) = build_service()

    retrieved_criteria = [
        build_retrieved_criterion(
            TRIAL_ID_1
        ),
    ]

    complete_criteria = [
        {
            "id": str(uuid4()),
            "trial_id": str(TRIAL_ID_1),
            "criteria_type": "Inclusion",
            "description": (
                "Patient must have Type 2 Diabetes."
            ),
        }
    ]

    monkeypatch.setattr(
        service,
        "_retrieve_matching_criteria",
        Mock(
            return_value=retrieved_criteria
        ),
    )

    monkeypatch.setattr(
        service,
        "_get_complete_trial_criteria",
        Mock(
            return_value=complete_criteria
        ),
    )

    valid_result = build_eligibility_result(
        TRIAL_ID_1
    )

    llm_service.evaluate_eligibility.return_value = [
        valid_result
    ]

    response = service.evaluate_eligibility(
        patient_note=(
            "54-year-old patient diagnosed with "
            "Type 2 Diabetes."
        ),
        hospital_id=HOSPITAL_ID,
        current_user=build_current_user(),
    )

    assert len(response.results) == 1

    assert (
        response.results[0].trial_ids_evaluated
        == [str(TRIAL_ID_1)]
    )

    assert (
        response.results[0].eligibility
        == EligibilityStatus.POSSIBLY_ELIGIBLE
    )

    llm_service.evaluate_eligibility.assert_called_once()


@pytest.mark.parametrize(
    ("quote", "note_owner_matches", "should_ground"),
    [
        ("no fever", True, False),
        ("patient reports no fever or chills", True, False),
        ("no fever or chills and no cough", False, False),
        ("no fever   or\nchills and no cough", True, True),
    ],
    ids=["short-generic", "case-changed", "another-patient", "whitespace-only-difference"],
)
def test_evidence_quotes_require_length_case_and_patient_ownership(
    monkeypatch, quote, note_owner_matches, should_ground,
):
    service, _, _, _, _, llm_service, _ = build_service()
    note_id = uuid4()
    evaluated_patient_id = uuid4()
    note_owner_id = evaluated_patient_id if note_owner_matches else uuid4()
    note_text = "Patient reports no fever\n  or chills and no cough."
    service.patient_note_repository = Mock()
    service.patient_note_repository.get_by_id.return_value = Mock(
        id=note_id,
        patient_id=note_owner_id,
        note=note_text,
    )
    service.patient_repository = Mock()
    service.patient_repository.get_patient_by_id.return_value = Mock(id=evaluated_patient_id)
    service.match_repository = None
    service.cache = Mock()
    service.cache.get.return_value = None

    monkeypatch.setattr(
        service,
        "_retrieve_matching_criteria",
        Mock(return_value=[build_retrieved_criterion(TRIAL_ID_1)]),
    )
    monkeypatch.setattr(
        service,
        "_get_complete_trial_criteria",
        Mock(return_value=[{
            "id": str(uuid4()),
            "trial_id": str(TRIAL_ID_1),
            "criteria_type": "Inclusion",
            "description": "No fever or chills.",
        }]),
    )
    result = build_eligibility_result(TRIAL_ID_1)
    result.criterion_verdicts = [
        CriterionVerdict(
            criterion="No fever or chills",
            verdict="satisfied",
            evidence_quote=quote,
            note_id=uuid4(),
        ),
    ]
    llm_service.evaluate_eligibility.return_value = [result]
    grounded_before = EVIDENCE_GROUNDED._value.get()
    dropped_before = EVIDENCE_DROPPED._value.get()

    response = service.evaluate_eligibility(
        patient_note=note_text,
        hospital_id=HOSPITAL_ID,
        current_user=build_current_user(),
        patient_id=evaluated_patient_id,
        note_id=note_id,
    )

    verdict = response.results[0].criterion_verdicts[0]
    assert verdict.grounded is should_ground
    assert verdict.evidence_quote == (quote if should_ground else None)
    assert verdict.note_id == (note_id if should_ground else None)
    service.patient_note_repository.get_by_id.assert_called_once_with(note_id, HOSPITAL_ID)
    assert EVIDENCE_GROUNDED._value.get() - grounded_before == int(should_ground)
    assert EVIDENCE_DROPPED._value.get() - dropped_before == int(not should_ground)


def test_evaluate_eligibility_returns_safe_abstention_for_unexpected_trial(
    monkeypatch,
):
    (
        service,
        _,
        _,
        _,
        _,
        llm_service,
        _,
    ) = build_service()

    unexpected_trial_id = uuid4()

    retrieved_criteria = [
        build_retrieved_criterion(
            TRIAL_ID_1
        ),
    ]

    complete_criteria = [
        {
            "id": str(uuid4()),
            "trial_id": str(TRIAL_ID_1),
            "criteria_type": "Inclusion",
            "description": (
                "Patient must have Type 2 Diabetes."
            ),
        }
    ]

    monkeypatch.setattr(
        service,
        "_retrieve_matching_criteria",
        Mock(
            return_value=retrieved_criteria
        ),
    )

    monkeypatch.setattr(
        service,
        "_get_complete_trial_criteria",
        Mock(
            return_value=complete_criteria
        ),
    )

    llm_service.evaluate_eligibility.return_value = [
        build_eligibility_result(
            unexpected_trial_id
        )
    ]

    response = service.evaluate_eligibility(
        patient_note=(
            "Patient has Type 2 Diabetes."
        ),
        hospital_id=HOSPITAL_ID,
        current_user=build_current_user(),
    )

    assert len(response.results) == 1

    result = response.results[0]

    assert (
        result.eligibility
        == EligibilityStatus.POSSIBLY_ELIGIBLE
    )

    assert result.confidence == 0.0

    assert result.trial_ids_evaluated == []


def test_evaluate_eligibility_returns_safe_abstention_for_duplicate_trials(
    monkeypatch,
):
    (
        service,
        _,
        _,
        _,
        _,
        llm_service,
        _,
    ) = build_service()

    retrieved_criteria = [
        build_retrieved_criterion(
            TRIAL_ID_1
        ),
    ]

    complete_criteria = [
        {
            "id": str(uuid4()),
            "trial_id": str(TRIAL_ID_1),
            "criteria_type": "Inclusion",
            "description": (
                "Patient must have Type 2 Diabetes."
            ),
        }
    ]

    monkeypatch.setattr(
        service,
        "_retrieve_matching_criteria",
        Mock(
            return_value=retrieved_criteria
        ),
    )

    monkeypatch.setattr(
        service,
        "_get_complete_trial_criteria",
        Mock(
            return_value=complete_criteria
        ),
    )

    llm_service.evaluate_eligibility.return_value = [
        build_eligibility_result(
            TRIAL_ID_1
        ),
        build_eligibility_result(
            TRIAL_ID_1
        ),
    ]

    response = service.evaluate_eligibility(
        patient_note=(
            "Patient has Type 2 Diabetes."
        ),
        hospital_id=HOSPITAL_ID,
        current_user=build_current_user(),
    )

    assert len(response.results) == 1

    result = response.results[0]

    assert (
        result.eligibility
        == EligibilityStatus.POSSIBLY_ELIGIBLE
    )

    assert result.confidence == 0.0

    assert result.trial_ids_evaluated == []


def test_evaluate_eligibility_returns_safe_abstention_for_missing_trial(
    monkeypatch,
):
    (
        service,
        _,
        _,
        _,
        _,
        llm_service,
        _,
    ) = build_service()

    retrieved_criteria = [
        build_retrieved_criterion(
            TRIAL_ID_1
        ),
        build_retrieved_criterion(
            TRIAL_ID_2
        ),
    ]

    complete_criteria = [
        {
            "id": str(uuid4()),
            "trial_id": str(TRIAL_ID_1),
            "criteria_type": "Inclusion",
            "description": "First trial criterion.",
        },
        {
            "id": str(uuid4()),
            "trial_id": str(TRIAL_ID_2),
            "criteria_type": "Inclusion",
            "description": "Second trial criterion.",
        },
    ]

    monkeypatch.setattr(
        service,
        "_retrieve_matching_criteria",
        Mock(
            return_value=retrieved_criteria
        ),
    )

    monkeypatch.setattr(
        service,
        "_get_complete_trial_criteria",
        Mock(
            return_value=complete_criteria
        ),
    )

    llm_service.evaluate_eligibility.return_value = [
        build_eligibility_result(
            TRIAL_ID_1
        )
    ]

    response = service.evaluate_eligibility(
        patient_note=(
            "Patient has Type 2 Diabetes."
        ),
        hospital_id=HOSPITAL_ID,
        current_user=build_current_user(),
    )

    assert len(response.results) == 1

    result = response.results[0]

    assert (
        result.eligibility
        == EligibilityStatus.POSSIBLY_ELIGIBLE
    )

    assert result.confidence == 0.0

    assert result.trial_ids_evaluated == []


def test_evaluate_eligibility_cross_tenant_or_missing_patient_raises_not_found_before_llm():
    from uuid import UUID

    from app.exceptions.api_exceptions import NotFoundException

    (
        service,
        repository,
        trial_criteria_repository,
        hospital_repository,
        _,
        llm_service,
        audit_service,
    ) = build_service()
    patient_repository = Mock()
    patient_repository.get_patient_by_id.return_value = None
    match_repository = Mock()
    service = MatchingService(
        repository=repository,
        trial_criteria_repository=trial_criteria_repository,
        hospital_repository=hospital_repository,
        embedding_service=service.embedding_service,
        llm_service=llm_service,
        audit_service=audit_service,
        match_repository=match_repository,
        patient_repository=patient_repository,
    )

    cross_tenant_patient_id = UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")
    nonexistent_patient_id = UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb")

    with pytest.raises(NotFoundException) as cross_exc:
        service.evaluate_eligibility(
            patient_note="Patient has Stage II colon cancer and ECOG 0.",
            hospital_id=HOSPITAL_ID,
            current_user=build_current_user(),
            patient_id=cross_tenant_patient_id,
        )

    with pytest.raises(NotFoundException) as missing_exc:
        service.evaluate_eligibility(
            patient_note="Patient has Stage II colon cancer and ECOG 0.",
            hospital_id=HOSPITAL_ID,
            current_user=build_current_user(),
            patient_id=nonexistent_patient_id,
        )

    assert cross_exc.value.message == "Patient not found."
    assert missing_exc.value.message == "Patient not found."
    assert cross_exc.value.status_code == 404
    assert missing_exc.value.status_code == 404
    llm_service.evaluate_eligibility.assert_not_called()
    repository.search_similar_criteria.assert_not_called()
    match_repository.save_patient_matches.assert_not_called()


def test_evaluate_endpoint_returns_identical_404_for_cross_tenant_and_missing_patient():
    from fastapi.testclient import TestClient

    from app.api.deps import get_current_hospital_id, get_current_user, get_matching_service
    from app.main import app

    (
        base_service,
        repository,
        trial_criteria_repository,
        hospital_repository,
        _,
        llm_service,
        audit_service,
    ) = build_service()
    patient_repository = Mock()
    patient_repository.get_patient_by_id.return_value = None
    match_repository = Mock()
    service = MatchingService(
        repository=repository,
        trial_criteria_repository=trial_criteria_repository,
        hospital_repository=hospital_repository,
        embedding_service=base_service.embedding_service,
        llm_service=llm_service,
        audit_service=audit_service,
        match_repository=match_repository,
        patient_repository=patient_repository,
    )

    app.dependency_overrides[get_current_user] = lambda: {
        **build_current_user(),
        "role": "PHYSICIAN",
    }
    app.dependency_overrides[get_current_hospital_id] = lambda: HOSPITAL_ID
    app.dependency_overrides[get_matching_service] = lambda: service

    try:
        with TestClient(app) as client:
            cross_resp = client.post(
                "/api/matching/evaluate",
                json={
                    "patient_note": "Patient has Stage II colon cancer and ECOG 0.",
                    "patient_id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
                },
            )
            missing_resp = client.post(
                "/api/matching/evaluate",
                json={
                    "patient_note": "Patient has Stage II colon cancer and ECOG 0.",
                    "patient_id": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
                },
            )
    finally:
        app.dependency_overrides.clear()

    assert cross_resp.status_code == 404
    assert missing_resp.status_code == 404
    assert cross_resp.json()["error"] == "NotFoundException"
    assert cross_resp.json()["message"] == "Patient not found."
    assert missing_resp.json()["message"] == cross_resp.json()["message"]
    llm_service.evaluate_eligibility.assert_not_called()
    match_repository.save_patient_matches.assert_not_called()


def test_evaluate_eligibility_grounds_verbatim_quote_with_note_and_rejects_fabricated_quote(
    monkeypatch,
):
    (
        service,
        _,
        _,
        _,
        _,
        llm_service,
        _,
    ) = build_service()

    patient_id = uuid4()
    note_id = uuid4()
    patient_note = "Confirmed Stage IV NSCLC with EGFR exon 19 deletion and ECOG 1."
    service.patient_repository = Mock()
    service.patient_repository.get_patient_by_id.return_value = Mock(id=patient_id)
    service.patient_note_repository = Mock()
    service.patient_note_repository.get_by_id.return_value = Mock(
        id=note_id,
        patient_id=patient_id,
        note=patient_note,
    )

    retrieved_criteria = [build_retrieved_criterion(TRIAL_ID_1)]
    complete_criteria = [
        {
            "id": str(uuid4()),
            "trial_id": str(TRIAL_ID_1),
            "criteria_type": "Inclusion",
            "description": "EGFR exon 19 deletion.",
        }
    ]

    monkeypatch.setattr(
        service,
        "_retrieve_matching_criteria",
        Mock(return_value=retrieved_criteria),
    )
    monkeypatch.setattr(
        service,
        "_get_complete_trial_criteria",
        Mock(return_value=complete_criteria),
    )

    llm_result = build_eligibility_result(TRIAL_ID_1)
    llm_result.criterion_verdicts = [
        CriterionVerdict(
            criterion="EGFR mutation",
            verdict="satisfied",
            evidence_quote="EGFR exon 19 deletion",
            grounded=True,
        ),
        CriterionVerdict(
            criterion="No CNS metastases",
            verdict="satisfied",
            evidence_quote="Brain MRI negative",
            grounded=True,
        ),
    ]
    llm_service.evaluate_eligibility.return_value = [llm_result]

    response = service.evaluate_eligibility(
        patient_note=patient_note,
        hospital_id=HOSPITAL_ID,
        current_user=build_current_user(),
        patient_id=patient_id,
        note_id=note_id,
    )

    assert len(response.results) == 1
    verdicts = response.results[0].criterion_verdicts
    assert verdicts[0].grounded is True
    assert verdicts[0].note_id == note_id
    assert verdicts[1].grounded is False
    assert verdicts[1].evidence_quote is None
    assert verdicts[1].note_id is None


def test_evaluate_eligibility_real_llm_scalar_id_and_hallucinated_abstention(
    monkeypatch,
):
    from app.services.llm_service import LLMService

    (
        service,
        _,
        _,
        _,
        _,
        _,
        audit_service,
    ) = build_service()
    llm_service = LLMService()
    service.llm_service = llm_service
    service.audit_service = audit_service

    patient_note = "Confirmed Stage IV NSCLC with EGFR exon 19 deletion and ECOG 1."
    retrieved_criteria = [build_retrieved_criterion(TRIAL_ID_1)]
    complete_criteria = [
        {
            "id": str(uuid4()),
            "trial_id": str(TRIAL_ID_1),
            "criteria_type": "Inclusion",
            "description": "EGFR exon 19 deletion.",
        }
    ]

    monkeypatch.setattr(
        service,
        "_retrieve_matching_criteria",
        Mock(return_value=retrieved_criteria),
    )
    monkeypatch.setattr(
        service,
        "_get_complete_trial_criteria",
        Mock(return_value=complete_criteria),
    )

    valid_llm_mock = Mock(
        return_value=[
            {
                "eligibility": "Eligible",
                "confidence": 0.88,
                "trial_ids_evaluated": str(TRIAL_ID_1),
                "matched_inclusion": ["EGFR exon 19 deletion"],
                "failed_inclusion": [],
                "satisfied_exclusion": [],
                "triggered_exclusion": [],
                "missing_information": [],
                "recommendation": "Proceed to screening.",
                "reasoning": "Meets EGFR inclusion criteria.",
            }
        ]
    )
    monkeypatch.setattr(llm_service, "_generate_raw_json", valid_llm_mock)
    valid_response = service.evaluate_eligibility(
        patient_note=patient_note,
        hospital_id=HOSPITAL_ID,
        current_user=build_current_user(),
    )
    valid_llm_mock.assert_called_once()
    assert valid_response.results[0].eligibility == EligibilityStatus.ELIGIBLE
    assert valid_response.results[0].trial_ids_evaluated == [str(TRIAL_ID_1)]

    hallucinated_llm_mock = Mock(
        return_value=[
            {
                "eligibility": "Eligible",
                "confidence": 0.91,
                "trial_ids_evaluated": "99999999-9999-9999-9999-999999999999",
                "matched_inclusion": ["EGFR exon 19 deletion"],
                "failed_inclusion": [],
                "satisfied_exclusion": [],
                "triggered_exclusion": [],
                "missing_information": [],
                "recommendation": "Proceed to screening.",
                "reasoning": "Hallucinated trial id.",
            }
        ]
    )
    monkeypatch.setattr(llm_service, "_generate_raw_json", hallucinated_llm_mock)
    abstained_response = service.evaluate_eligibility(
        patient_note=patient_note,
        hospital_id=HOSPITAL_ID,
        current_user=build_current_user(),
    )
    hallucinated_llm_mock.assert_called_once()
    assert abstained_response.results[0].eligibility == EligibilityStatus.POSSIBLY_ELIGIBLE
    assert abstained_response.results[0].confidence == 0.0
    assert abstained_response.results[0].trial_ids_evaluated == []
