"""
Tests for trial update HTTP method parity (PUT/PATCH) and RBAC alignment
between the FastAPI AI Service and frontend permission matrix.
"""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api.deps import (
    get_current_hospital_id,
    get_current_user,
    get_matching_service,
    get_trial_service,
)
from app.main import app
from app.schemas.trial import TrialUpdate
from app.services.task_registry import record_task_tenant
from app.services.trial_service import TrialService


def _make_user(role: str, hospital_id: str) -> dict:
    return {
        "sub": str(uuid4()),
        "email": f"{role.lower()}@hospital.org",
        "role": role,
        "hospital_id": hospital_id,
    }


def _make_trial_obj(trial_id):
    now = datetime.now(UTC)
    return SimpleNamespace(
        id=trial_id,
        title="Test Oncology Trial",
        brief_summary="Summary",
        condition="NSCLC",
        phase="Phase 3",
        status="Recruiting",
        created_at=now,
        updated_at=now,
        criteria=[],
    )


@pytest.fixture(autouse=True)
def clear_overrides():
    yield
    app.dependency_overrides.clear()


@pytest.mark.parametrize(
    "role",
    ["SYSTEM_ADMIN", "HOSPITAL_ADMIN", "RESEARCH_COORDINATOR", "PHYSICIAN", "TRIAL_SPONSOR"],
)
def test_trial_read_endpoints_allow_authorized_roles(role):
    hospital_id = uuid4()
    trial_id = uuid4()
    trial_obj = _make_trial_obj(trial_id)

    mock_service = MagicMock()
    mock_service.list_trials.return_value = [trial_obj]
    mock_service.get_trial.return_value = trial_obj

    app.dependency_overrides[get_current_user] = lambda: _make_user(role, str(hospital_id))
    app.dependency_overrides[get_current_hospital_id] = lambda: hospital_id
    app.dependency_overrides[get_trial_service] = lambda: mock_service

    with TestClient(app) as client:
        list_res = client.get("/api/trials")
        get_res = client.get(f"/api/trials/{trial_id}")

    assert list_res.status_code == 200
    assert len(list_res.json()) == 1
    assert get_res.status_code == 200
    assert get_res.json()["id"] == str(trial_id)


def test_trial_read_endpoints_reject_patient():
    hospital_id = uuid4()
    app.dependency_overrides[get_current_user] = lambda: _make_user("PATIENT", str(hospital_id))
    app.dependency_overrides[get_current_hospital_id] = lambda: hospital_id
    app.dependency_overrides[get_trial_service] = lambda: MagicMock()

    with TestClient(app) as client:
        assert client.get("/api/trials").status_code == 403
        assert client.get(f"/api/trials/{uuid4()}").status_code == 403


@pytest.mark.parametrize("role", ["PHYSICIAN", "TRIAL_SPONSOR", "PATIENT"])
def test_trial_write_endpoints_reject_non_admin_researcher(role):
    hospital_id = uuid4()
    trial_id = uuid4()
    app.dependency_overrides[get_current_user] = lambda: _make_user(role, str(hospital_id))
    app.dependency_overrides[get_current_hospital_id] = lambda: hospital_id
    app.dependency_overrides[get_trial_service] = lambda: MagicMock()

    with TestClient(app) as client:
        assert client.post("/api/trials", json={"title": "T"}).status_code == 403
        assert client.put(f"/api/trials/{trial_id}", json={"title": "T"}).status_code == 403
        assert client.patch(f"/api/trials/{trial_id}", json={"title": "T"}).status_code == 403
        assert client.delete(f"/api/trials/{trial_id}").status_code == 403


@pytest.mark.parametrize("method", ["put", "patch"])
def test_trial_update_supports_put_and_patch(method):
    hospital_id = uuid4()
    trial_id = uuid4()
    trial_obj = _make_trial_obj(trial_id)

    mock_service = MagicMock()
    mock_service.update_trial.return_value = trial_obj

    app.dependency_overrides[get_current_user] = lambda: _make_user(
        "RESEARCH_COORDINATOR", str(hospital_id)
    )
    app.dependency_overrides[get_current_hospital_id] = lambda: hospital_id
    app.dependency_overrides[get_trial_service] = lambda: mock_service

    with TestClient(app) as client:
        res = getattr(client, method)(
            f"/api/trials/{trial_id}",
            json={"status": "Active"},
        )

    assert res.status_code == 200
    assert res.json()["id"] == str(trial_id)
    mock_service.update_trial.assert_called_once()


def test_matching_endpoints_allow_physician():
    hospital_id = uuid4()
    mock_matching = MagicMock()
    mock_matching.find_matching_criteria.return_value = {
        "query": "Stage IV NSCLC with EGFR exon 19 deletion.",
        "total_matches": 0,
        "returned_matches": 0,
        "similarity_threshold": 0.75,
        "matches": [],
    }
    mock_matching.evaluate_eligibility.return_value = {"results": []}

    app.dependency_overrides[get_current_user] = lambda: _make_user(
        "PHYSICIAN", str(hospital_id)
    )
    app.dependency_overrides[get_current_hospital_id] = lambda: hospital_id
    app.dependency_overrides[get_matching_service] = lambda: mock_matching

    payload = {"patient_note": "Stage IV NSCLC with EGFR exon 19 deletion and ECOG 1."}
    with TestClient(app) as client:
        search_res = client.post("/api/matching/search", json=payload)
        eval_res = client.post("/api/matching/evaluate", json=payload)

    assert search_res.status_code == 200
    assert eval_res.status_code == 200


@pytest.mark.parametrize("role", ["TRIAL_SPONSOR", "PATIENT"])
def test_matching_endpoints_reject_sponsor_and_patient(role):
    hospital_id = uuid4()
    app.dependency_overrides[get_current_user] = lambda: _make_user(role, str(hospital_id))
    app.dependency_overrides[get_current_hospital_id] = lambda: hospital_id
    app.dependency_overrides[get_matching_service] = lambda: MagicMock()

    payload = {"patient_note": "Stage IV NSCLC with EGFR exon 19 deletion and ECOG 1."}
    with TestClient(app) as client:
        assert client.post("/api/matching/search", json=payload).status_code == 403
        assert client.post("/api/matching/evaluate", json=payload).status_code == 403


def test_trial_delete_restricts_research_coordinator_and_allows_admin():
    hospital_id = uuid4()
    trial_id = uuid4()
    mock_service = MagicMock()
    mock_service.delete_trial.return_value = True

    app.dependency_overrides[get_current_hospital_id] = lambda: hospital_id
    app.dependency_overrides[get_trial_service] = lambda: mock_service

    app.dependency_overrides[get_current_user] = lambda: _make_user(
        "RESEARCH_COORDINATOR", str(hospital_id)
    )
    with TestClient(app) as client:
        assert client.delete(f"/api/trials/{trial_id}").status_code == 403

    app.dependency_overrides[get_current_user] = lambda: _make_user(
        "HOSPITAL_ADMIN", str(hospital_id)
    )
    with TestClient(app) as client:
        assert client.delete(f"/api/trials/{trial_id}").status_code == 204


def test_trial_upload_status_enforces_tenant_isolation():
    hospital_a = uuid4()
    hospital_b = uuid4()
    task_id = str(uuid4())
    record_task_tenant(task_id, hospital_a)

    app.dependency_overrides[get_current_user] = lambda: _make_user(
        "RESEARCH_COORDINATOR", str(hospital_b)
    )
    app.dependency_overrides[get_current_hospital_id] = lambda: hospital_b
    with TestClient(app) as client:
        assert client.get(f"/api/trials/upload/status/{task_id}").status_code == 403
        assert client.get(f"/api/trials/upload/status/{uuid4()}").status_code == 404

    mock_result = MagicMock()
    mock_result.status = "SUCCESS"
    mock_result.successful.return_value = True
    mock_result.failed.return_value = False
    mock_result.result = {"trial_id": str(uuid4()), "hospital_id": str(hospital_a)}

    app.dependency_overrides[get_current_user] = lambda: _make_user(
        "RESEARCH_COORDINATOR", str(hospital_a)
    )
    app.dependency_overrides[get_current_hospital_id] = lambda: hospital_a
    with patch("app.api.routes.trial.AsyncResult", return_value=mock_result):
        with TestClient(app) as client:
            res = client.get(f"/api/trials/upload/status/{task_id}")
    assert res.status_code == 200
    assert "hospital_id" not in res.json()["result"]


def test_trial_update_preserves_criteria_in_embedding():
    hospital_id = uuid4()
    trial_id = uuid4()
    trial_obj = _make_trial_obj(trial_id)
    trial_obj.criteria = [
        SimpleNamespace(criteria_type="INCLUSION", description="EGFR Exon 19 deletion"),
        SimpleNamespace(criteria_type="EXCLUSION", description="Prior Osimertinib"),
    ]

    mock_repo = MagicMock()
    mock_repo.get_trial_by_id.return_value = trial_obj
    mock_emb = MagicMock()

    service = TrialService(
        repository=mock_repo,
        criteria_repository=MagicMock(),
        pdf_service=MagicMock(),
        text_cleaner=MagicMock(),
        llm_service=MagicMock(),
        embedding_service=mock_emb,
        audit_service=MagicMock(),
    )
    service.update_trial(trial_id, hospital_id, TrialUpdate(status="Active"))

    emb_call_text = mock_emb.create_or_update_trial_embedding.call_args.kwargs["text"]
    assert "EGFR Exon 19 deletion" in emb_call_text
    assert "Prior Osimertinib" in emb_call_text
