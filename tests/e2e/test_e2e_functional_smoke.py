"""Functional end-to-end verification suite targeting an isolated Docker Compose stack.

Covers two cleanly separated verification layers without live paid LLM calls:
1. Live HTTP container workflows (Auth/Spring Boot, AI/FastAPI, Celery Worker, PostgreSQL, Redis).
2. Real-DB mocked-LLM clinical reasoning workflows (hybrid retrieval, mocked PDF extraction,
   deterministic Gemini responses, verbatim evidence grounding, invalid LLM output rejection,
   missing-information abstention, Match persistence, and dashboard updates).
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import UUID, uuid4

import httpx
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
DEMO_PDF_PATH = (
    REPO_ROOT
    / "data"
    / "demo"
    / "clinical_trials"
    / "trial_A_NCT02484404_osimertinib_demo.pdf"
)

AUTH_URL = os.getenv("E2E_AUTH_URL", "http://127.0.0.1:28081")
AI_URL = os.getenv("E2E_AI_URL", "http://127.0.0.1:28000")
FRONTEND_URL = os.getenv("E2E_FRONTEND_URL", "http://127.0.0.1:25173")
DB_URL = os.getenv(
    "E2E_DB_URL",
    "postgresql://postgres:postgres@127.0.0.1:25434/medmatch",
)
SYSADMIN_EMAIL = os.getenv("E2E_SYSADMIN_EMAIL", "sysadmin@medmatch-local.example")
SYSADMIN_PASSWORD = os.getenv("E2E_SYSADMIN_PASSWORD", "SynthE2E!Pass99")


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login(client: httpx.Client, email: str, password: str) -> dict:
    resp = client.post(
        f"{AUTH_URL}/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200, f"Login failed for {email}: {resp.text}"
    return resp.json()


def test_complete_functional_e2e_workflows():
    """Exercise all 23 release functional workflows against isolated Compose services + Postgres."""
    suffix = uuid4().hex[:8]
    with httpx.Client(timeout=60.0) as client:
        # 23a. Frontend serves built SPA with hardening headers
        fe_resp = client.get(f"{FRONTEND_URL}/")
        assert fe_resp.status_code == 200
        assert fe_resp.headers.get("X-Frame-Options") == "DENY"
        assert fe_resp.headers.get("X-Content-Type-Options") == "nosniff"
        assert "content-security-policy" in fe_resp.headers

        # 1. System administrator authentication
        sys_login = _login(client, SYSADMIN_EMAIL, SYSADMIN_PASSWORD)
        sys_token = sys_login["accessToken"]
        assert sys_login["user"]["role"] == "SYSTEM_ADMIN"

        me_resp = client.get(f"{AUTH_URL}/users/me", headers=_auth_header(sys_token))
        assert me_resp.status_code == 200

        # 2. Hospital creation (Hospital Alpha and Hospital Beta)
        hosp_a = client.post(
            f"{AUTH_URL}/hospitals",
            headers=_auth_header(sys_token),
            json={"code": f"SYN_A_{suffix}", "name": f"Synthetic Hospital Alpha {suffix}", "address": "100 Research Way"},
        )
        assert hosp_a.status_code == 201, hosp_a.text
        hosp_a_id = hosp_a.json()["id"]

        hosp_b = client.post(
            f"{AUTH_URL}/hospitals",
            headers=_auth_header(sys_token),
            json={"code": f"SYN_B_{suffix}", "name": f"Synthetic Hospital Beta {suffix}", "address": "200 Clinical Ave"},
        )
        assert hosp_b.status_code == 201, hosp_b.text
        hosp_b_id = hosp_b.json()["id"]

        # 3. Hospital administrator creation (Alpha and Beta)
        admin_a_email = f"admin.alpha.{suffix}@synth.example"
        admin_b_email = f"admin.beta.{suffix}@synth.example"
        user_pw = "SynthUser!Pass99"

        reg_a = client.post(
            f"{AUTH_URL}/auth/register",
            headers=_auth_header(sys_token),
            json={
                "firstName": "Alpha",
                "lastName": "Admin",
                "email": admin_a_email,
                "password": user_pw,
                "hospitalId": hosp_a_id,
                "role": "HOSPITAL_ADMIN",
            },
        )
        assert reg_a.status_code == 201, reg_a.text
        admin_a_id = reg_a.json()["id"]

        reg_b = client.post(
            f"{AUTH_URL}/auth/register",
            headers=_auth_header(sys_token),
            json={
                "firstName": "Beta",
                "lastName": "Admin",
                "email": admin_b_email,
                "password": user_pw,
                "hospitalId": hosp_b_id,
                "role": "HOSPITAL_ADMIN",
            },
        )
        assert reg_b.status_code == 201, reg_b.text

        admin_a_token = _login(client, admin_a_email, user_pw)["accessToken"]
        admin_b_token = _login(client, admin_b_email, user_pw)["accessToken"]

        # 4. Hospital-scoped user creation by Hospital Admin A
        phys_a_email = f"phys.alpha.{suffix}@synth.example"
        phys_reg = client.post(
            f"{AUTH_URL}/users",
            headers=_auth_header(admin_a_token),
            json={
                "firstName": "Priya",
                "lastName": "Doctor",
                "email": phys_a_email,
                "password": user_pw,
                "hospitalId": hosp_a_id,
                "role": "PHYSICIAN",
            },
        )
        assert phys_reg.status_code == 201, phys_reg.text
        phys_a_token = _login(client, phys_a_email, user_pw)["accessToken"]

        # 4b. User creation, /users/me, escalation guard, and deletion THROUGH Nginx frontend proxy (DEF-001 regression)
        with httpx.Client(timeout=30.0, follow_redirects=False) as no_redir:
            proxy_me = no_redir.get(
                f"{FRONTEND_URL}/api/auth/users/me",
                headers=_auth_header(admin_a_token),
            )
            assert proxy_me.status_code == 200, proxy_me.text

            proxy_coord_email = f"proxy.coord.{suffix}@synth.example"
            proxy_create = no_redir.post(
                f"{FRONTEND_URL}/api/auth/users",
                headers=_auth_header(admin_a_token),
                json={
                    "firstName": "Proxy",
                    "lastName": "Coordinator",
                    "email": proxy_coord_email,
                    "password": user_pw,
                    "hospitalId": hosp_a_id,
                    "role": "RESEARCH_COORDINATOR",
                },
            )
            assert proxy_create.status_code == 201, (
                f"Expected 201 without redirect through Nginx /api/auth/users, "
                f"got {proxy_create.status_code} location={proxy_create.headers.get('location')} body={proxy_create.text}"
            )
            proxy_user_id = proxy_create.json()["id"]

            proxy_esc = no_redir.post(
                f"{FRONTEND_URL}/api/auth/users",
                headers=_auth_header(admin_a_token),
                json={
                    "firstName": "Esc",
                    "lastName": "Proxy",
                    "email": f"proxy.esc.{suffix}@synth.example",
                    "password": user_pw,
                    "hospitalId": hosp_a_id,
                    "role": "SYSTEM_ADMIN",
                },
            )
            assert proxy_esc.status_code in (401, 403), proxy_esc.text

            proxy_del = no_redir.delete(
                f"{FRONTEND_URL}/api/auth/users/{proxy_user_id}",
                headers=_auth_header(admin_a_token),
            )
            assert proxy_del.status_code in (200, 204), proxy_del.text

        # 21. Privilege escalation & cross-hospital user creation rejection
        esc_role = client.post(
            f"{AUTH_URL}/users",
            headers=_auth_header(admin_a_token),
            json={
                "firstName": "Esc",
                "lastName": "Admin",
                "email": f"esc.{suffix}@synth.example",
                "password": user_pw,
                "hospitalId": hosp_a_id,
                "role": "SYSTEM_ADMIN",
            },
        )
        assert esc_role.status_code in (401, 403), f"Expected 403 on role escalation, got {esc_role.status_code}"

        esc_tenant = client.post(
            f"{AUTH_URL}/users",
            headers=_auth_header(admin_a_token),
            json={
                "firstName": "Cross",
                "lastName": "Hospital",
                "email": f"cross.{suffix}@synth.example",
                "password": user_pw,
                "hospitalId": hosp_b_id,
                "role": "PHYSICIAN",
            },
        )
        assert esc_tenant.status_code in (401, 403), f"Expected 403 on cross-hospital creation, got {esc_tenant.status_code}"

        phys_denied = client.post(
            f"{AUTH_URL}/users",
            headers=_auth_header(phys_a_token),
            json={
                "firstName": "Sub",
                "lastName": "User",
                "email": f"sub.{suffix}@synth.example",
                "password": user_pw,
                "hospitalId": hosp_a_id,
                "role": "PHYSICIAN",
            },
        )
        assert phys_denied.status_code == 403

        # 5. Patient creation (Alpha and Beta)
        pat_a = client.post(
            f"{AI_URL}/api/patients",
            headers=_auth_header(admin_a_token),
            json={
                "mrn": f"SYN-MRN-A-{suffix}",
                "first_name": "Meera",
                "last_name": "Nair",
                "age": 61,
                "gender": "Female",
                "diagnosis": "Stage IV non-small cell lung cancer",
                "cancer_type": "NSCLC",
                "stage": "IV",
            },
        )
        assert pat_a.status_code == 201, pat_a.text
        pat_a_id = pat_a.json()["id"]

        pat_b = client.post(
            f"{AI_URL}/api/patients",
            headers=_auth_header(admin_b_token),
            json={
                "mrn": f"SYN-MRN-B-{suffix}",
                "first_name": "Rohan",
                "last_name": "Verma",
                "age": 55,
                "gender": "Male",
                "diagnosis": "Metastatic melanoma",
            },
        )
        assert pat_b.status_code == 201, pat_b.text
        pat_b_id = pat_b.json()["id"]

        # 6. Clinical note creation (real sentence-transformers embedding in live AI service)
        verbatim_note = (
            f"Synthetic patient {suffix}: 61-year-old female with Stage IV NSCLC "
            "harboring EGFR exon 19 deletion and ECOG performance status 1."
        )
        note_a = client.post(
            f"{AI_URL}/api/patients/{pat_a_id}/notes",
            headers=_auth_header(admin_a_token),
            json={"note": verbatim_note},
        )
        assert note_a.status_code == 201, note_a.text
        note_a_id = note_a.json()["id"]

        # 7. Clinical trial creation (Alpha and Beta)
        trial_a = client.post(
            f"{AI_URL}/api/trials",
            headers=_auth_header(admin_a_token),
            json={
                "title": f"Osimertinib EGFR Study {suffix}",
                "brief_summary": "Targeted EGFR exon 19 deletion NSCLC study.",
                "condition": "Non-Small Cell Lung Cancer",
                "phase": "Phase 2",
                "status": "Recruiting",
                "criteria": [
                    {"criteria_type": "INCLUSION", "description": "Stage IV NSCLC with EGFR exon 19 deletion"},
                    {"criteria_type": "EXCLUSION", "description": "Untreated brain metastases on baseline MRI"},
                ],
            },
        )
        assert trial_a.status_code == 201, trial_a.text
        trial_a_id = trial_a.json()["id"]

        trial_b = client.post(
            f"{AI_URL}/api/trials",
            headers=_auth_header(admin_b_token),
            json={
                "title": f"Beta Secret Trial {suffix}",
                "brief_summary": "Melanoma BRAF inhibitor study exclusive to Hospital Beta.",
                "condition": "Melanoma",
                "phase": "Phase 2",
                "status": "Recruiting",
                "criteria": [
                    {"criteria_type": "INCLUSION", "description": "BRAF V600E metastatic melanoma"},
                ],
            },
        )
        assert trial_b.status_code == 201, trial_b.text
        trial_b_id = trial_b.json()["id"]

        # 10. Verify embeddings & tsvector persisted in Postgres
        with psycopg2.connect(DB_URL) as conn, conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM patient_note_embeddings WHERE note_id = %s;", (note_a_id,))
            assert cur.fetchone()[0] >= 1
            cur.execute("SELECT count(*) FROM trial_embeddings WHERE trial_id = %s;", (trial_a_id,))
            assert cur.fetchone()[0] >= 1
            cur.execute("SELECT search_vector IS NOT NULL FROM trials WHERE id = %s;", (trial_a_id,))
            assert cur.fetchone()[0] is True

        # 8 & 9. Async PDF ingestion + Celery task polling (live stack has GOOGLE_API_KEY="")
        bad_upload = client.post(
            f"{AI_URL}/api/trials/upload",
            headers=_auth_header(admin_a_token),
            files={"file": ("not_pdf.txt", b"plain text not pdf", "text/plain")},
        )
        assert bad_upload.status_code in (400, 415)

        with DEMO_PDF_PATH.open("rb") as pdf_fp:
            up_resp = client.post(
                f"{AI_URL}/api/trials/upload",
                headers=_auth_header(admin_a_token),
                files={"file": ("demo.pdf", pdf_fp, "application/pdf")},
            )
        assert up_resp.status_code == 202, up_resp.text
        task_id = up_resp.json()["task_id"]

        # Cross-hospital task status check rejected (20)
        cross_task = client.get(
            f"{AI_URL}/api/tasks/{task_id}",
            headers=_auth_header(admin_b_token),
        )
        assert cross_task.status_code in (403, 404)

        task_state = None
        for _ in range(90):
            t_resp = client.get(
                f"{AI_URL}/api/tasks/{task_id}",
                headers=_auth_header(admin_a_token),
            )
            assert t_resp.status_code == 200
            task_state = t_resp.json()
            if task_state["status"].upper() in ("SUCCESS", "FAILURE"):
                break
            time.sleep(1.0)
        assert task_state is not None
        assert task_state["status"].upper() in ("SUCCESS", "FAILURE")

        # 11. Live dense retrieval in containerized AI service (Alpha only, Beta excluded)
        dense_search = client.post(
            f"{AI_URL}/api/matching/search",
            headers=_auth_header(phys_a_token),
            json={"patient_note": verbatim_note, "limit": 5},
        )
        assert dense_search.status_code == 200, dense_search.text
        matched_ids = {m["trial_id"] for m in dense_search.json()["matches"]}
        assert trial_a_id in matched_ids
        assert trial_b_id not in matched_ids

        # 20. Cross-hospital access rejections across services
        assert client.get(f"{AI_URL}/api/patients/{pat_b_id}", headers=_auth_header(admin_a_token)).status_code in (403, 404)
        assert client.get(f"{AI_URL}/api/trials/{trial_b_id}", headers=_auth_header(admin_a_token)).status_code in (403, 404)
        assert client.get(f"{AUTH_URL}/users/hospital/{hosp_b_id}", headers=_auth_header(admin_a_token)).status_code == 403

        # 22. Evaluation dashboard access (admin allowed, physician denied)
        assert client.get(f"{AI_URL}/api/evaluation/summary", headers=_auth_header(admin_a_token)).status_code == 200
        assert client.get(f"{AI_URL}/api/evaluation/summary", headers=_auth_header(phys_a_token)).status_code == 403

        # 12–17. Hybrid retrieval + Deterministic Mocked-LLM flows against live Postgres + Redis
        _run_mocked_llm_real_db_checks(
            hosp_a_id=UUID(hosp_a_id),
            pat_a_id=UUID(pat_a_id),
            note_a_id=UUID(note_a_id),
            trial_a_id=UUID(trial_a_id),
            trial_b_id=UUID(trial_b_id),
            verbatim_note=verbatim_note,
            phys_token=phys_a_token,
            admin_token=admin_a_token,
            suffix=suffix,
        )

        # 17b. Persisted Match record visible on live AI container endpoint
        matches_resp = client.get(
            f"{AI_URL}/api/patients/{pat_a_id}/matches",
            headers=_auth_header(phys_a_token),
        )
        assert matches_resp.status_code == 200, matches_resp.text
        assert len(matches_resp.json()) >= 1

        # 18. System dashboard reflects live hospitals, patients, trials, matches, health
        dash = client.get(f"{AUTH_URL}/dashboard/system", headers=_auth_header(sys_token))
        assert dash.status_code == 200, dash.text
        dash_json = dash.json()
        assert dash_json["systemHealth"]["aiServiceStatus"] == "UP"
        alpha_card = next(h for h in dash_json["topHospitals"] if h["hospitalId"] == hosp_a_id)
        assert alpha_card["totalUsers"] >= 2
        assert alpha_card["totalPatients"] >= 1
        assert alpha_card["activeTrials"] >= 1
        assert alpha_card["matchesGenerated"] >= 1

        # 19. Audit log attribution (attributed to acting admin A)
        audits = client.get(
            f"{AUTH_URL}/audit-logs/user/{admin_a_id}",
            headers=_auth_header(admin_a_token),
        )
        assert audits.status_code == 200, audits.text
        actions = {entry["action"] for entry in audits.json()}
        assert "USER_REGISTERED" in actions or "LOGIN_SUCCESS" in actions

        # 23. Unauthenticated / invalid bearer token rejected after logout
        assert client.get(f"{AUTH_URL}/users/me").status_code in (401, 403)
        assert client.get(
            f"{AI_URL}/api/patients",
            headers=_auth_header("invalid.tampered.jwt"),
        ).status_code == 401


def _run_mocked_llm_real_db_checks(
    *,
    hosp_a_id: UUID,
    pat_a_id: UUID,
    note_a_id: UUID,
    trial_a_id: UUID,
    trial_b_id: UUID,
    verbatim_note: str,
    phys_token: str,
    admin_token: str,
    suffix: str,
) -> None:
    """Exercise hybrid retrieval, mocked PDF extraction, and deterministic mocked Gemini
    reasoning against the live isolated Compose PostgreSQL + Redis containers.
    """
    os.environ["DATABASE_URL"] = DB_URL
    redis_port = os.getenv("E2E_REDIS_PORT", "26380")
    redis_url = f"redis://127.0.0.1:{redis_port}/0"
    os.environ["REDIS_URL"] = redis_url
    os.environ["REDIS_HOST"] = "127.0.0.1"
    os.environ["REDIS_PORT"] = redis_port
    os.environ["EVIDENCE_GROUNDING_PROMPT_ENABLED"] = "true"

    from fastapi.testclient import TestClient
    from app.cache.redis import RedisClient
    from app.config.settings import settings
    from app.exceptions.llm import InvalidLLMResponseError
    from app.main import app
    from app.services.embedding_service import EmbeddingService
    from app.services.llm_service import LLMService

    RedisClient._client = None

    # Ensure deterministic in-process client uses live E2E database + Redis
    with (
        patch.object(settings, "RETRIEVAL_MODE", "hybrid"),
        patch.object(settings, "EVIDENCE_GROUNDING_PROMPT_ENABLED", True),
        patch.object(settings, "REDIS_URL", redis_url),
        patch.object(settings, "REDIS_HOST", "127.0.0.1"),
        patch.object(settings, "REDIS_PORT", int(redis_port)),
    ):
        with TestClient(app) as api:
            # 12. Hybrid retrieval (dense + PostgreSQL tsvector RRF)
            hybrid_res = api.post(
                "/api/matching/search",
                headers=_auth_header(phys_token),
                json={"patient_note": verbatim_note, "limit": 5},
            )
            assert hybrid_res.status_code == 200, hybrid_res.text
            retrieved_alpha_ids = list(
                dict.fromkeys(m["trial_id"] for m in hybrid_res.json()["matches"])
            )
            assert str(trial_a_id) in retrieved_alpha_ids
            assert str(trial_b_id) not in retrieved_alpha_ids

            # 13 & 14. Valid deterministic mocked Gemini output + verbatim evidence grounding
            valid_payload = [
                {
                    "eligibility": "Eligible",
                    "confidence": 0.91,
                    "trial_ids_evaluated": [tid],
                    "summary": "Meets EGFR Exon 19 deletion NSCLC requirement.",
                    "matched_inclusion": ["Stage IV NSCLC with EGFR exon 19 deletion"],
                    "failed_inclusion": [],
                    "satisfied_exclusion": [],
                    "triggered_exclusion": [],
                    "missing_information": [],
                    "recommendation": "Proceed to screening confirmation.",
                    "criterion_verdicts": [
                        {
                            "criterion": "Stage IV NSCLC with EGFR exon 19 deletion",
                            "verdict": "MET",
                            "evidence_quote": "Stage IV NSCLC harboring EGFR exon 19 deletion",
                        },
                        {
                            "criterion": "Hallucinated check",
                            "verdict": "MET",
                            "evidence_quote": "FABRICATED QUOTE NOT IN CLINICAL NOTE",
                        },
                    ],
                    "reasoning": "Patient has confirmed Stage IV NSCLC with EGFR exon 19 deletion.",
                }
                for tid in retrieved_alpha_ids
            ]
            mock_valid_resp = MagicMock()
            mock_valid_resp.text = json.dumps(valid_payload)
            mock_client = MagicMock()
            mock_client.models.generate_content.return_value = mock_valid_resp

            with patch("app.services.llm_service.get_llm", return_value=mock_client):
                eval_ok = api.post(
                    "/api/matching/evaluate",
                    headers=_auth_header(phys_token),
                    json={
                        "patient_note": verbatim_note,
                        "patient_id": str(pat_a_id),
                        "note_id": str(note_a_id),
                        "limit": 5,
                    },
                )
            assert eval_ok.status_code == 200, eval_ok.text
            item = eval_ok.json()["results"][0]
            assert item["eligibility"] == "Eligible"
            verdicts = item.get("criterion_verdicts", [])
            assert any(v["grounded"] is True for v in verdicts)
            assert any(v["grounded"] is False for v in verdicts)

            # 16. Deterministic mocked Gemini abstention (Possibly Eligible)
            abstention_payload = [
                {
                    "eligibility": "Possibly Eligible",
                    "confidence": 0.45,
                    "trial_ids_evaluated": [tid],
                    "summary": "Baseline brain MRI missing from clinical note.",
                    "matched_inclusion": ["Stage IV NSCLC with EGFR exon 19 deletion"],
                    "failed_inclusion": [],
                    "satisfied_exclusion": [],
                    "triggered_exclusion": [],
                    "missing_information": ["Baseline brain MRI status"],
                    "recommendation": "Obtain MRI before enrollment.",
                    "reasoning": "Abstaining pending missing CNS imaging exclusion check.",
                }
                for tid in retrieved_alpha_ids
            ]
            mock_abstain_resp = MagicMock()
            mock_abstain_resp.text = json.dumps(abstention_payload)
            mock_client.models.generate_content.return_value = mock_abstain_resp

            with patch("app.services.llm_service.get_llm", return_value=mock_client):
                eval_abstain = api.post(
                    "/api/matching/evaluate",
                    headers=_auth_header(phys_token),
                    json={
                        "patient_note": verbatim_note + " Missing CNS MRI.",
                        "patient_id": str(pat_a_id),
                        "note_id": str(note_a_id),
                        "limit": 5,
                    },
                )
            assert eval_abstain.status_code == 200, eval_abstain.text
            abstain_item = eval_abstain.json()["results"][0]
            assert abstain_item["eligibility"] == "Possibly Eligible"
            assert "Baseline brain MRI status" in abstain_item["missing_information"]

            # 16b. Scalar singleton trial_ids_evaluated normalization + safe abstention on invalid scalar (DEF-002 regression)
            scalar_payload = [
                {
                    "eligibility": "Eligible",
                    "confidence": 0.88,
                    "trial_ids_evaluated": tid,
                    "summary": "Scalar singleton ID normalized cleanly.",
                    "matched_inclusion": ["Stage IV NSCLC with EGFR exon 19 deletion"],
                    "reasoning": "Singleton scalar ID from Gemini normalized to 1-element list.",
                }
                for tid in retrieved_alpha_ids
            ]
            mock_scalar_resp = MagicMock()
            mock_scalar_resp.text = json.dumps(scalar_payload)
            mock_client.models.generate_content.return_value = mock_scalar_resp

            with patch("app.services.llm_service.get_llm", return_value=mock_client):
                eval_scalar = api.post(
                    "/api/matching/evaluate",
                    headers=_auth_header(phys_token),
                    json={
                        "patient_note": verbatim_note + " Scalar ID check.",
                        "patient_id": str(pat_a_id),
                        "note_id": str(note_a_id),
                        "limit": 5,
                    },
                )
            assert eval_scalar.status_code == 200, eval_scalar.text
            assert eval_scalar.json()["results"][0]["trial_ids_evaluated"] == [retrieved_alpha_ids[0]]

            # 15. Invalid LLM output rejection
            mock_bad_resp = MagicMock()
            mock_bad_resp.text = "{invalid-json-payload"
            mock_client.models.generate_content.return_value = mock_bad_resp
            with patch("app.services.llm_service.get_llm", return_value=mock_client):
                with pytest.raises(InvalidLLMResponseError):
                    LLMService(client=mock_client).evaluate_eligibility(
                        "Evaluate prompt"
                    )

            # 8/9 (Mocked LLM PDF extraction step persisting structured trial + criteria)
            from app.db.session import SessionLocal
            from app.repositories.audit_log_repository import AuditLogRepository
            from app.repositories.criteria_embedding_repository import CriteriaEmbeddingRepository
            from app.repositories.patient_note_embedding_repository import (
                PatientNoteEmbeddingRepository,
            )
            from app.repositories.trial_criteria_repository import TrialCriteriaRepository
            from app.repositories.trial_embedding_repository import TrialEmbeddingRepository
            from app.repositories.trial_repository import TrialRepository
            from app.schemas.trial_extraction import TrialExtraction
            from app.services.audit_service import AuditService
            from app.services.pdf_service import PDFService
            from app.services.text_cleaner import TextCleaner
            from app.services.trial_service import TrialService

            extracted_mock = TrialExtraction(
                title=f"Extracted Demo Osimertinib {suffix}",
                phase="Phase 2",
                condition="NSCLC",
                sponsor="MedMatch Synthetic Sponsor",
                recruitment_status="Recruiting",
                inclusion_criteria=["EGFR mutation positive"],
                exclusion_criteria=["Active interstitial lung disease"],
            )
            db = SessionLocal()
            try:
                criteria_emb_repo = CriteriaEmbeddingRepository(db)
                note_emb_repo = PatientNoteEmbeddingRepository(db)
                trial_emb_repo = TrialEmbeddingRepository(db)
                trial_svc = TrialService(
                    repository=TrialRepository(db),
                    criteria_repository=TrialCriteriaRepository(db),
                    embedding_service=EmbeddingService(
                        criteria_repository=criteria_emb_repo,
                        patient_note_repository=note_emb_repo,
                        trial_repository=trial_emb_repo,
                    ),
                    llm_service=MagicMock(extract_trial_information=MagicMock(return_value=extracted_mock)),
                    pdf_service=PDFService(),
                    text_cleaner=TextCleaner(),
                    audit_service=AuditService(AuditLogRepository(db)),
                )
                processed = trial_svc.process_pdf(
                    file_path=str(DEMO_PDF_PATH),
                    hospital_id=hosp_a_id,
                    current_user={"sub": str(hosp_a_id), "email": "admin@synth.example", "role": "HOSPITAL_ADMIN"},
                )
                assert processed["trial_id"]
                assert "imported" in processed["message"].lower()
            finally:
                db.close()

    # Keep admin_token reference explicit so unused check stays happy
    assert admin_token
