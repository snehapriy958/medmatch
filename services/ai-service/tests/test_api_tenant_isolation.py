"""Cross-hospital API tests using real RS256 bearer tokens and tenant-scoped stores."""

from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.api.deps import (
    get_match_repository,
    get_matching_service,
    get_patient_note_service,
    get_patient_service,
    get_pdf_service,
    get_trial_service,
)
from app.main import app
from app.services.task_registry import clear_in_memory_task_tenants
from route_coverage_manifest import OPTIONAL_TWO_HOSPITAL_ROUTES, TWO_HOSPITAL_ROUTES


def _namespace(**fields):
    now = datetime.now(UTC)
    defaults = {"created_at": now, "updated_at": now}
    defaults.update(fields)
    return SimpleNamespace(**defaults)


def _token(private_key: str, hospital_id: UUID, subject: str) -> str:
    now = int(datetime.now(UTC).timestamp())
    return jwt.encode(
        {
            "sub": subject,
            "email": f"{subject}@example.test",
            "role": "HOSPITAL_ADMIN",
            "hospital_id": str(hospital_id),
            "iat": now,
            "exp": now + 3600,
        },
        private_key,
        algorithm="RS256",
    )


class TenantStore:
    def __init__(self, upload_dir: Path):
        self.hospital_a = uuid4()
        self.hospital_b = uuid4()
        self.patients = {}
        self.notes = {}
        self.trials = {}
        self.matches = []
        self.upload_dir = upload_dir
        self._seed()

    def _seed(self):
        for hospital_id, label in ((self.hospital_a, "A"), (self.hospital_b, "B")):
            patient = _namespace(
                id=uuid4(), mrn=f"MRN-{label}", first_name=f"Patient{label}",
                last_name="Test", age=55, gender="Female", diagnosis="NSCLC",
                cancer_type="Lung", stage="IV", phone=None, email=None,
                hospital_id=hospital_id, status="ACTIVE", match_count=1,
            )
            trial = _namespace(
                id=uuid4(), title=f"Trial {label}", brief_summary="Protocol",
                condition="NSCLC", phase="Phase 2", status="Recruiting", criteria=[],
                hospital_id=hospital_id,
            )
            self.patients[patient.id] = patient
            self.trials[trial.id] = trial
            self.notes[patient.id] = [
                _namespace(id=uuid4(), patient_id=patient.id, note=f"Note for {label}")
            ]
            self.matches.append(self._make_match(patient, trial))
        self.patient_a = next(p for p in self.patients.values() if p.hospital_id == self.hospital_a)
        self.patient_b = next(p for p in self.patients.values() if p.hospital_id == self.hospital_b)
        self.trial_a = next(t for t in self.trials.values() if t.hospital_id == self.hospital_a)
        self.trial_b = next(t for t in self.trials.values() if t.hospital_id == self.hospital_b)

    @staticmethod
    def _make_match(patient, trial):
        return _namespace(
            id=uuid4(), patient_id=patient.id, trial_id=trial.id,
            hospital_id=patient.hospital_id, trial=trial, confidence=0.8,
            overall_status="Possibly Eligible", matched_criteria=[], failed_criteria=[],
            missing_information=["Labs"], explanation="Review required", model_version="mock",
        )

    def _patient(self, patient_id, hospital_id):
        patient = self.patients.get(patient_id)
        return patient if patient and patient.hospital_id == hospital_id else None

    def _trial(self, trial_id, hospital_id):
        trial = self.trials.get(trial_id)
        return trial if trial and trial.hospital_id == hospital_id else None

    # PatientService API
    def list_patients(self, hospital_id):
        return [p for p in self.patients.values() if p.hospital_id == hospital_id]

    def get_patient(self, patient_id, hospital_id):
        return self._patient(patient_id, hospital_id)

    def create_patient(self, patient_data, hospital_id, current_user):
        data = patient_data.model_dump()
        patient = _namespace(id=uuid4(), hospital_id=hospital_id, status="ACTIVE", match_count=0, **data)
        self.patients[patient.id] = patient
        return patient

    def update_patient(self, patient_id, hospital_id, patient_data, current_user):
        patient = self._patient(patient_id, hospital_id)
        if patient is None:
            return None
        for name, value in patient_data.model_dump(exclude_unset=True).items():
            setattr(patient, name, value)
        return patient

    def delete_patient(self, patient_id, hospital_id, current_user):
        patient = self._patient(patient_id, hospital_id)
        if patient is None:
            return False
        del self.patients[patient_id]
        return True

    # PatientNoteService API
    def create_note(self, patient_id, note_data, hospital_id, current_user):
        if self._patient(patient_id, hospital_id) is None:
            raise HTTPException(status_code=404, detail="Patient not found.")
        note = _namespace(id=uuid4(), patient_id=patient_id, note=note_data.note)
        self.notes.setdefault(patient_id, []).append(note)
        return note

    def list_notes(self, patient_id, hospital_id):
        if self._patient(patient_id, hospital_id) is None:
            raise HTTPException(status_code=404, detail="Patient not found.")
        return list(self.notes.get(patient_id, []))

    # TrialService API
    def list_trials(self, hospital_id):
        return [t for t in self.trials.values() if t.hospital_id == hospital_id]

    def get_trial(self, trial_id, hospital_id):
        return self._trial(trial_id, hospital_id)

    def create_trial(self, trial_data, hospital_id, current_user):
        data = trial_data.model_dump()
        criteria = data.pop("criteria", [])
        trial = _namespace(id=uuid4(), hospital_id=hospital_id, criteria=criteria, **data)
        self.trials[trial.id] = trial
        return trial

    def update_trial(self, trial_id, hospital_id, trial_data, current_user):
        trial = self._trial(trial_id, hospital_id)
        if trial is None:
            return None
        for name, value in trial_data.model_dump(exclude_unset=True, exclude_none=True).items():
            setattr(trial, name, value)
        return trial

    def delete_trial(self, trial_id, hospital_id, current_user):
        if self._trial(trial_id, hospital_id) is None:
            return False
        del self.trials[trial_id]
        return True

    # Matching and repository API
    def find_matching_criteria(self, patient_note, hospital_id, limit):
        from app.schemas.matching import MatchingResponse, MatchingResult

        trials = self.list_trials(hospital_id)[:limit]
        matches = [
            MatchingResult(
                id=uuid4(), trial_id=t.id, title=t.title, condition=t.condition,
                phase=t.phase, status=t.status, brief_summary=t.brief_summary,
                criteria_type="INCLUSION", description="Review protocol", distance=0.1,
            )
            for t in trials
        ]
        return MatchingResponse(
            query=patient_note, total_matches=len(matches), returned_matches=len(matches),
            similarity_threshold=0.75, matches=matches,
        )

    def evaluate_eligibility(
        self,
        patient_note,
        hospital_id,
        current_user,
        limit=10,
        patient_id=None,
        note_id=None,
    ):
        from app.schemas.eligibility import EligibilityEvaluationResponse, EligibilityResponse

        if patient_id is not None and self._patient(patient_id, hospital_id) is None:
            raise HTTPException(status_code=404, detail="Patient not found in authenticated hospital.")
        results = [
            EligibilityResponse(
                eligibility="Possibly Eligible", confidence=0.0,
                trial_ids_evaluated=[str(t.id)], summary="", reasoning="Mocked abstention.",
            )
            for t in self.list_trials(hospital_id)[:limit]
        ]
        return EligibilityEvaluationResponse(results=results)

    def list_matches_for_patient(self, patient_id, hospital_id):
        return [m for m in self.matches if m.patient_id == patient_id and m.hospital_id == hospital_id]

    def get_hospital_summary(self, hospital_id, start_dt=None, end_dt=None):
        own = [m for m in self.matches if m.hospital_id == hospital_id]
        return {
            "total_evaluations": len(own), "eligible_count": 0,
            "possibly_eligible_count": len(own), "not_eligible_count": 0,
            "patients_matched_count": len({m.patient_id for m in own}),
        }

    def save_pdf(self, upload):
        path = self.upload_dir / f"{uuid4()}.pdf"
        path.write_bytes(upload.file.read())
        return path


@pytest.fixture
def tenant_api(monkeypatch, tmp_path):
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = private.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    public_pem = private.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode()
    monkeypatch.setattr("app.config.security.PUBLIC_KEY", public_pem)
    store = TenantStore(tmp_path)
    app.dependency_overrides.clear()
    app.dependency_overrides.update({
        get_patient_service: lambda: store,
        get_patient_note_service: lambda: store,
        get_trial_service: lambda: store,
        get_pdf_service: lambda: store,
        get_matching_service: lambda: store,
        get_match_repository: lambda: store,
    })
    headers = {
        "a": {"Authorization": f"Bearer {_token(private_pem, store.hospital_a, 'user-a')}"},
        "b": {"Authorization": f"Bearer {_token(private_pem, store.hospital_b, 'user-b')}"},
    }
    clear_in_memory_task_tenants()
    try:
        with TestClient(app) as client:
            yield SimpleNamespace(client=client, store=store, headers=headers)
    finally:
        app.dependency_overrides.clear()
        clear_in_memory_task_tenants()


def test_patients_notes_and_patient_matches_are_hospital_scoped(tenant_api):
    api, s = tenant_api, tenant_api.store
    c = api.client
    b = api.headers["b"]

    listed = c.get("/api/patients", headers=b)
    assert listed.status_code == 200
    assert [p["id"] for p in listed.json()["patients"]] == [str(s.patient_b.id)]
    assert c.get(f"/api/patients/{s.patient_a.id}", headers=b).status_code == 404
    assert c.put(f"/api/patients/{s.patient_a.id}", headers=b, json={"diagnosis": "changed"}).status_code == 404
    assert s.patient_a.diagnosis == "NSCLC"
    assert c.delete(f"/api/patients/{s.patient_a.id}", headers=b).status_code == 404
    assert s.patient_a.id in s.patients

    own_created = c.post(
        "/api/patients", headers=b,
        json={"mrn": "MRN-B2", "first_name": "New", "last_name": "Patient", "age": 40,
              "gender": "Female", "diagnosis": "NSCLC"},
    )
    assert own_created.status_code == 201
    created_body = own_created.json()
    assert created_body.get("hospital_id", created_body.get("hospitalId")) == str(s.hospital_b)

    assert c.get(f"/api/patients/{s.patient_a.id}/notes", headers=b).status_code == 404
    assert c.post(f"/api/patients/{s.patient_a.id}/notes", headers=b, json={"note": "A private clinical note"}).status_code == 404
    own_note = c.post(f"/api/patients/{s.patient_b.id}/notes", headers=b, json={"note": "B's new note"})
    assert own_note.status_code == 201
    assert own_note.json()["note"] == "B's new note"
    assert {n["note"] for n in c.get(f"/api/patients/{s.patient_b.id}/notes", headers=b).json()} == {
        "Note for B", "B's new note",
    }
    from scripts.check_tenant_route_coverage import registered_routes

    if ("GET", "/api/patients/{patient_id}/matches") in registered_routes():
        assert c.get(f"/api/patients/{s.patient_a.id}/matches", headers=b).status_code == 404


def test_profile_claims_are_bound_to_each_hospital(tenant_api):
    api = tenant_api
    profile_a = api.client.get("/api/profile", headers=api.headers["a"])
    profile_b = api.client.get("/api/profile", headers=api.headers["b"])
    assert profile_a.status_code == profile_b.status_code == 200
    assert profile_a.json()["user"]["hospital_id"] == str(api.store.hospital_a)
    assert profile_b.json()["user"]["hospital_id"] == str(api.store.hospital_b)
    assert profile_a.json()["user"]["hospital_id"] != profile_b.json()["user"]["hospital_id"]


def test_tenant_test_route_manifest_covers_registered_hospital_routes():
    from scripts.check_tenant_route_coverage import EXEMPT_ROUTES, registered_routes

    routes = registered_routes()
    assert TWO_HOSPITAL_ROUTES <= routes
    assert not (
        routes
        - TWO_HOSPITAL_ROUTES
        - OPTIONAL_TWO_HOSPITAL_ROUTES
        - EXEMPT_ROUTES.keys()
    )


def test_trials_upload_and_task_status_are_hospital_scoped(tenant_api, monkeypatch):
    api, s = tenant_api, tenant_api.store
    c, b, a = api.client, api.headers["b"], api.headers["a"]

    listed = c.get("/api/trials", headers=b)
    assert listed.status_code == 200
    assert [trial["id"] for trial in listed.json()] == [str(s.trial_b.id)]
    assert c.get(f"/api/trials/{s.trial_a.id}", headers=b).status_code == 404
    assert c.put(f"/api/trials/{s.trial_a.id}", headers=b, json={"title": "stolen"}).status_code == 404
    assert c.patch(f"/api/trials/{s.trial_a.id}", headers=b, json={"title": "stolen"}).status_code == 404
    assert s.trial_a.title == "Trial A"
    assert c.delete(f"/api/trials/{s.trial_a.id}", headers=b).status_code == 404
    assert s.trial_a.id in s.trials

    created = c.post("/api/trials", headers=b, json={"title": "Trial B2"})
    assert created.status_code == 201
    assert created.json()["title"] == "Trial B2"

    task_id = str(uuid4())
    monkeypatch.setattr("app.api.routes.trial.process_trial", SimpleNamespace(
        app=None, delay=lambda **_: SimpleNamespace(id=task_id),
    ))
    upload = c.post(
        "/api/trials/upload", headers=b,
        files={"file": ("protocol.pdf", b"%PDF-1.4 demo", "application/pdf")},
    )
    assert upload.status_code == 202
    uploaded_task_id = upload.json()["task_id"]
    status_result = SimpleNamespace(
        status="SUCCESS", successful=lambda: True, failed=lambda: False,
        result={"hospital_id": str(s.hospital_b), "trial_id": str(s.trial_b.id)},
    )
    monkeypatch.setattr("app.api.routes.trial.AsyncResult", lambda *a, **k: status_result)
    monkeypatch.setattr("app.api.routes.tasks.AsyncResult", lambda *a, **k: status_result)
    assert c.get(f"/api/trials/upload/status/{uploaded_task_id}", headers=a).status_code == 403
    assert c.get(f"/api/tasks/{uploaded_task_id}", headers=a).status_code == 403
    own_status = c.get(f"/api/trials/upload/status/{uploaded_task_id}", headers=b)
    assert own_status.status_code == 200
    assert "hospital_id" not in own_status.json()["result"]
    assert c.get(f"/api/tasks/{uploaded_task_id}", headers=b).status_code == 200


def test_matching_search_evaluate_summary_and_patient_match_reads_are_scoped(tenant_api):
    api, s = tenant_api, tenant_api.store
    c, a, b = api.client, api.headers["a"], api.headers["b"]
    payload = {"patient_note": "Patient has NSCLC and a complete relevant clinical history."}

    search_b = c.post("/api/matching/search", headers=b, json=payload)
    assert search_b.status_code == 200
    assert [m["trial_id"] for m in search_b.json()["matches"]] == [str(s.trial_b.id)]
    eval_b = c.post("/api/matching/evaluate", headers=b, json=payload)
    assert eval_b.status_code == 200
    assert {trial_id for r in eval_b.json()["results"] for trial_id in r["trial_ids_evaluated"]} == {str(s.trial_b.id)}
    cross_patient = c.post(
        "/api/matching/evaluate", headers=b,
        json={**payload, "patient_id": str(s.patient_a.id)},
    )
    from app.api.routes.matching import MatchingRequest
    from scripts.check_tenant_route_coverage import registered_routes

    if "patient_id" in MatchingRequest.model_fields:
        assert cross_patient.status_code == 404

    routes = registered_routes()
    if ("GET", "/api/patients/{patient_id}/matches") in routes:
        assert c.get(f"/api/patients/{s.patient_b.id}/matches", headers=b).json()[0]["trial_id"] == str(s.trial_b.id)
        assert c.get(f"/api/patients/{s.patient_a.id}/matches", headers=b).status_code == 404
    if ("GET", "/api/matching/summary") in routes:
        summary = c.get("/api/matching/summary", headers=b)
        assert summary.status_code == 200
        assert summary.json()["total_evaluations"] == 1


@pytest.mark.parametrize(
    "path",
    ["/api/evaluation/overview", "/api/evaluation/performance", "/api/evaluation/safety",
     "/api/evaluation/ablations", "/api/evaluation/summary"],
)
def test_evaluation_artifacts_are_public_benchmarks_not_hospital_data(tenant_api, path):
    api = tenant_api
    response_a = api.client.get(path, headers=api.headers["a"])
    response_b = api.client.get(path, headers=api.headers["b"])
    assert response_a.status_code == response_b.status_code == 200
    assert response_a.json() == response_b.json()
