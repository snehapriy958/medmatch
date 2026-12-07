"""
Unit tests for matching enrichment, LLM extra-key normalization,
match persistence, patient matches endpoint, and trial criteria creation.
"""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock
from uuid import uuid4

from fastapi.testclient import TestClient

from app.api.deps import (
    get_current_hospital_id,
    get_current_user,
    get_match_repository,
    get_patient_service,
)
from app.main import app
from app.schemas.eligibility import EligibilityResponse, EligibilityStatus
from app.schemas.trial import CriterionCreate, TrialCreate
from app.services.llm_service import LLMService
from app.services.matching_service import MatchingService
from app.services.trial_service import TrialService


def test_llm_evaluate_eligibility_normalizes_extra_keys():
    service = LLMService.__new__(LLMService)
    trial_id = str(uuid4())
    service._generate_raw_json = Mock(
        return_value=[
            {
                "eligibility": "Possibly Eligible",
                "eligibility_decision": "Possibly Eligible",
                "unexpected_llm_field": "ignored",
                "confidence": 0.65,
                "trial_ids_evaluated": [trial_id],
                "summary": "Missing lab values.",
                "matched_inclusion": ["Type 2 Diabetes"],
                "failed_inclusion": [],
                "satisfied_exclusion": [],
                "triggered_exclusion": [],
                "missing_information": ["HbA1c"],
                "recommendation": "Check HbA1c.",
                "matched_criteria": ["Type 2 Diabetes"],
                "failed_criteria": [],
                "reasoning": "Diagnosis matches, HbA1c unknown.",
            }
        ]
    )

    results = service.evaluate_eligibility(prompt="Evaluate patient")
    assert len(results) == 1
    assert results[0].eligibility == EligibilityStatus.POSSIBLY_ELIGIBLE


def test_matching_service_enriches_trial_metadata_and_persists_matches():
    hospital_id = uuid4()
    patient_id = uuid4()
    trial_id = uuid4()
    user_id = uuid4()

    matching_repo = MagicMock()
    matching_repo.find_similar_criteria.return_value = [
        {
            "id": uuid4(),
            "trial_id": trial_id,
            "title": "Phase 3 Osimertinib Study",
            "condition": "NSCLC",
            "phase": "Phase 3",
            "status": "Recruiting",
            "brief_summary": "EGFR exon 19 study",
            "criteria_type": "INCLUSION",
            "description": "EGFR exon 19 deletion",
            "distance": 0.25,
        }
    ]

    criterion = SimpleNamespace(
        id=uuid4(),
        trial_id=trial_id,
        criteria_type="INCLUSION",
        description="EGFR exon 19 deletion",
    )
    criteria_repo = MagicMock()
    criteria_repo.list_by_trial_ids.return_value = [criterion]

    hospital_repo = MagicMock()
    hospital_repo.get_by_id.return_value = SimpleNamespace(name="Apollo Hospital")

    emb_service = MagicMock()
    emb_service.generate_embedding.return_value = [0.1] * 384

    llm_service = MagicMock()
    llm_service.evaluate_eligibility.return_value = [
        EligibilityResponse(
            eligibility=EligibilityStatus.ELIGIBLE,
            confidence=0.95,
            trial_ids_evaluated=[str(trial_id)],
            summary="Eligible for Osimertinib trial.",
            matched_inclusion=["EGFR exon 19 deletion"],
            reasoning="All criteria explicitly satisfied.",
        )
    ]

    patient_obj = SimpleNamespace(id=patient_id, hospital_id=hospital_id, match_count=0)
    patient_repo = MagicMock()
    patient_repo.get_patient_by_id.return_value = patient_obj

    match_repo = MagicMock()
    match_repo.get_by_patient_and_trial.return_value = None
    match_repo.count_positive_matches_for_patient.return_value = 1

    service = MatchingService(
        repository=matching_repo,
        trial_criteria_repository=criteria_repo,
        hospital_repository=hospital_repo,
        embedding_service=emb_service,
        llm_service=llm_service,
        audit_service=MagicMock(),
        match_repository=match_repo,
        patient_repository=patient_repo,
    )
    service.cache = MagicMock()
    service.cache.get.return_value = None

    response = service.evaluate_eligibility(
        patient_note="58yo female with Stage IV NSCLC, EGFR exon 19 deletion.",
        hospital_id=hospital_id,
        current_user={
            "sub": str(user_id),
            "email": "dr@test.com",
            "role": "PHYSICIAN",
            "hospital_id": str(hospital_id),
        },
        limit=3,
        patient_id=patient_id,
    )

    assert len(response.results) == 1
    assert response.results[0].trial_title == "Phase 3 Osimertinib Study"
    assert response.results[0].trial_condition == "NSCLC"
    assert response.results[0].trial_phase == "Phase 3"
    assert response.results[0].trial_status == "Recruiting"
    match_repo.create_match.assert_called_once()
    match_repo.commit.assert_called_once()
    assert patient_obj.match_count == 1


def test_list_patient_matches_endpoint_returns_enriched_matches():
    hospital_id = uuid4()
    patient_id = uuid4()
    trial_id = uuid4()
    now = datetime.now(UTC)

    mock_patient_service = MagicMock()
    mock_patient_service.get_patient.return_value = SimpleNamespace(id=patient_id)

    mock_match_repo = MagicMock()
    mock_match_repo.list_matches_for_patient.return_value = [
        SimpleNamespace(
            id=uuid4(),
            patient_id=patient_id,
            trial_id=trial_id,
            hospital_id=hospital_id,
            trial=SimpleNamespace(
                title="Phase II Diabetes Study",
                condition="Type 2 Diabetes",
                phase="Phase II",
                status="Recruiting",
            ),
            confidence=0.92,
            overall_status="Eligible",
            matched_criteria=["Confirmed Type 2 Diabetes"],
            failed_criteria=[],
            missing_information=[],
            explanation="Meets all criteria.",
            model_version="gemini-2.5-flash",
            created_at=now,
            updated_at=now,
        )
    ]

    app.dependency_overrides[get_current_user] = lambda: {
        "sub": str(uuid4()),
        "email": "dr@test.com",
        "role": "PHYSICIAN",
        "hospital_id": str(hospital_id),
    }
    app.dependency_overrides[get_current_hospital_id] = lambda: hospital_id
    app.dependency_overrides[get_patient_service] = lambda: mock_patient_service
    app.dependency_overrides[get_match_repository] = lambda: mock_match_repo

    try:
        with TestClient(app) as client:
            res = client.get(f"/api/patients/{patient_id}/matches")
        assert res.status_code == 200
        body = res.json()
        assert len(body) == 1
        assert body[0]["trial_title"] == "Phase II Diabetes Study"
        assert body[0]["overall_status"] == "Eligible"
    finally:
        app.dependency_overrides.clear()


def test_create_trial_synthesizes_default_criterion_when_omitted():
    hospital_id = uuid4()
    trial_repo = MagicMock()
    trial_repo.find_existing_trial.return_value = None
    criteria_repo = MagicMock()
    emb_service = MagicMock()

    service = TrialService(
        repository=trial_repo,
        criteria_repository=criteria_repo,
        pdf_service=MagicMock(),
        text_cleaner=MagicMock(),
        llm_service=MagicMock(),
        embedding_service=emb_service,
        audit_service=MagicMock(),
    )

    service.create_trial(
        TrialCreate(
            title="Manual Diabetes Trial",
            condition="Type 2 Diabetes",
            brief_summary="Adults with T2DM.",
        ),
        hospital_id=hospital_id,
    )

    criteria_repo.create.assert_called_once()
    emb_service.create_trial_embedding.assert_called_once()
    emb_service.create_or_update_trial_embedding.assert_called_once()


def test_create_trial_uses_supplied_criteria():
    hospital_id = uuid4()
    trial_repo = MagicMock()
    trial_repo.find_existing_trial.return_value = None
    criteria_repo = MagicMock()
    emb_service = MagicMock()

    service = TrialService(
        repository=trial_repo,
        criteria_repository=criteria_repo,
        pdf_service=MagicMock(),
        text_cleaner=MagicMock(),
        llm_service=MagicMock(),
        embedding_service=emb_service,
        audit_service=MagicMock(),
    )

    service.create_trial(
        TrialCreate(
            title="Manual NSCLC Trial",
            condition="NSCLC",
            criteria=[
                CriterionCreate(criteria_type="INCLUSION", description="EGFR Exon 19 deletion"),
                CriterionCreate(criteria_type="EXCLUSION", description="Prior Osimertinib"),
            ],
        ),
        hospital_id=hospital_id,
    )

    assert criteria_repo.create.call_count == 2
    assert emb_service.create_trial_embedding.call_count == 2


def test_get_matching_summary_returns_counts_and_respects_sponsor_privacy():
    hospital_id = uuid4()
    mock_match_repo = MagicMock()
    mock_match_repo.get_hospital_summary.return_value = {
        "total_evaluations": 14,
        "eligible_count": 3,
        "possibly_eligible_count": 4,
        "not_eligible_count": 7,
        "patients_matched_count": 5,
    }

    app.dependency_overrides[get_current_hospital_id] = lambda: hospital_id
    app.dependency_overrides[get_match_repository] = lambda: mock_match_repo

    try:
        app.dependency_overrides[get_current_user] = lambda: {
            "sub": str(uuid4()),
            "email": "dr@test.com",
            "role": "PHYSICIAN",
            "hospital_id": str(hospital_id),
        }
        with TestClient(app) as client:
            res = client.get("/api/matching/summary?start_date=2026-12-01&end_date=2026-12-03")
        assert res.status_code == 200
        assert res.json() == {
            "total_evaluations": 14,
            "eligible_count": 3,
            "possibly_eligible_count": 4,
            "not_eligible_count": 7,
            "patients_matched_count": 5,
        }
        mock_match_repo.get_hospital_summary.assert_called_once()

        # Sponsors can view aggregate evaluation metrics without patient counts
        app.dependency_overrides[get_current_user] = lambda: {
            "sub": str(uuid4()),
            "email": "sponsor@test.com",
            "role": "TRIAL_SPONSOR",
            "hospital_id": str(hospital_id),
        }
        with TestClient(app) as client:
            sponsor_res = client.get("/api/matching/summary")
        assert sponsor_res.status_code == 200
        assert sponsor_res.json()["total_evaluations"] == 14
        assert sponsor_res.json()["patients_matched_count"] is None
    finally:
        app.dependency_overrides.clear()


def test_audit_service_commits_by_default_and_skips_when_false():
    from app.services.audit_service import AuditService

    repo = MagicMock()
    created_row = SimpleNamespace(
        id=uuid4(),
        performed_by_id=uuid4(),
        performed_by_username="dr@test.com",
        performed_by_role="PHYSICIAN",
        hospital_id=uuid4(),
        hospital_name="Apollo",
        action="ELIGIBILITY_EVALUATED",
        resource_type="Matching",
        resource_id=None,
        details="Eligibility=Eligible",
        created_at=datetime.now(UTC),
    )
    repo.create.return_value = created_row

    svc = AuditService(repository=repo)
    svc.log(action="ELIGIBILITY_EVALUATED", resource_type="Matching")
    repo.commit.assert_called_once()

    repo.reset_mock()
    svc.log(action="CREATE_TRIAL", resource_type="Trial", commit=False)
    repo.commit.assert_not_called()
