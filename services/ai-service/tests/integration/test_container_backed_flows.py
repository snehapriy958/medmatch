"""Optional PostgreSQL/Redis integration smoke tests using disposable containers."""

import os
import pytest
from uuid import uuid4
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

_REQUIRE_CONTAINER_TESTS = os.getenv("MEDMATCH_REQUIRE_CONTAINER_TESTS", "").strip().lower() in {
    "1",
    "true",
    "yes",
}


def _import_or_require(module_name: str):
    try:
        return pytest.importorskip(module_name)
    except pytest.skip.Exception as exc:
        if _REQUIRE_CONTAINER_TESTS:
            pytest.fail(
                f"Required Testcontainers dependency unavailable: {module_name} ({exc})"
            )
        raise


_import_or_require("testcontainers.postgres")
_import_or_require("testcontainers.redis")

from testcontainers.postgres import PostgresContainer
from testcontainers.redis import RedisContainer

from app.db.base import Base
import app.models  # noqa: F401 - register all mapped tables before create_all
from app.models.hospital import Hospital
from app.models.patient import Patient
from app.models.patient_note import PatientNote
from app.models.trial import Trial
from app.models.trial_criteria import TrialCriteria
from app.models.trial_embedding import TrialEmbedding
from app.models.criteria_embedding import CriteriaEmbedding
from app.repositories.match_repository import MatchRepository
from app.repositories.matching_repository import MatchingRepository
from app.repositories.hospital_repository import HospitalRepository
from app.repositories.patient_note_repository import PatientNoteRepository
from app.repositories.patient_repository import PatientRepository
from app.repositories.trial_criteria_repository import TrialCriteriaRepository
from app.repositories.trial_repository import TrialRepository
from app.schemas.eligibility import EligibilityResponse, EligibilityStatus
from app.services.matching_service import MatchingService


@pytest.fixture(scope="module")
def services():
    postgres = PostgresContainer("pgvector/pgvector:pg17", driver="psycopg2")
    redis = RedisContainer("redis:8-alpine")
    try:
        postgres.start()
        redis.start()
    except Exception as exc:
        for container in (redis, postgres):
            try:
                container.stop()
            except Exception:
                pass
        message = f"Docker-backed integration services unavailable: {type(exc).__name__}: {exc}"
        if _REQUIRE_CONTAINER_TESTS:
            pytest.fail(message)
        pytest.skip(message)

    engine = create_engine(postgres.get_connection_url())
    try:
        with engine.begin() as connection:
            connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        Base.metadata.create_all(engine)
        yield engine, redis
    finally:
        engine.dispose()
        for container in (redis, postgres):
            try:
                container.stop()
            except Exception:
                pass


def test_postgres_patient_note_trial_and_match_flows_are_tenant_scoped(services):
    engine, _ = services
    session_factory = sessionmaker(bind=engine)
    hospital_a_id, hospital_b_id = uuid4(), uuid4()
    with session_factory() as session:
        session.add_all([
            Hospital(id=hospital_a_id, code="A", name="Hospital A"),
            Hospital(id=hospital_b_id, code="B", name="Hospital B"),
        ])
        session.flush()
        patient_a = Patient(
            hospital_id=hospital_a_id, mrn="A-1", first_name="Patient A",
            last_name="Test", age=55, gender="Female", diagnosis="NSCLC",
        )
        patient_b = Patient(
            hospital_id=hospital_b_id, mrn="B-1", first_name="Patient B",
            last_name="Test", age=55, gender="Female", diagnosis="NSCLC",
        )
        trial_a = Trial(hospital_id=hospital_a_id, title="Trial A")
        trial_b = Trial(hospital_id=hospital_b_id, title="Trial B")
        session.add_all([patient_a, patient_b, trial_a, trial_b])
        session.flush()
        note_a = PatientNote(patient_id=patient_a.id, note="Private note A")
        note_b = PatientNote(patient_id=patient_b.id, note="Private note B")
        session.add_all([note_a, note_b])
        session.commit()

        patients = PatientRepository(session)
        notes = PatientNoteRepository(session)
        trials = TrialRepository(session)
        matches = MatchRepository(session)
        assert [p.id for p in patients.list_patients(hospital_b_id)] == [patient_b.id]
        assert patients.get_patient_by_id(patient_a.id, hospital_b_id) is None
        assert [n.id for n in notes.list_by_patient(patient_b.id, hospital_b_id)] == [note_b.id]
        assert notes.get_by_id(note_a.id, hospital_b_id) is None
        assert [t.id for t in trials.list_trials(hospital_b_id)] == [trial_b.id]
        assert trials.get_trial_by_id(trial_a.id, hospital_b_id) is None
        assert matches.list_matches_for_patient(patient_a.id, hospital_b_id) == []


def test_redis_task_ownership_metadata_round_trips(services, monkeypatch):
    _, redis_container = services

    from app.cache.redis import RedisClient
    from app.services.task_registry import clear_in_memory_task_tenants, get_task_tenant, record_task_tenant

    client = redis_container.get_client(decode_responses=True)
    monkeypatch.setattr(RedisClient, "get_client", staticmethod(lambda: client))
    monkeypatch.setattr("app.services.task_registry.settings.ENVIRONMENT", "production")
    clear_in_memory_task_tenants()
    tenant = "0f0e1f45-b080-4e00-b8aa-f30215170ac0"
    task_id = "container-backed-task"
    record_task_tenant(task_id, tenant)
    assert get_task_tenant(task_id) == tenant
    client.close()


def test_postgres_matching_search_and_evaluate_exclude_other_hospital_trials(services):
    engine, _ = services
    session_factory = sessionmaker(bind=engine)
    vector = [1.0] + [0.0] * 383
    hospital_a_id, hospital_b_id = uuid4(), uuid4()
    trial_ids = {}
    with session_factory() as session:
        hospital_a = Hospital(id=hospital_a_id, code="MATCH-A", name="Hospital A")
        hospital_b = Hospital(id=hospital_b_id, code="MATCH-B", name="Hospital B")
        session.add_all([hospital_a, hospital_b])
        session.flush()

        for hospital_id, label in ((hospital_a_id, "A"), (hospital_b_id, "B")):
            trial = Trial(hospital_id=hospital_id, title=f"Matching Trial {label}")
            session.add(trial)
            session.flush()
            trial_ids[label] = trial.id
            criterion = TrialCriteria(
                trial_id=trial.id,
                criteria_type="INCLUSION",
                description=f"Confirmed NSCLC for hospital {label}",
            )
            session.add(criterion)
            session.flush()
            session.add_all([
                TrialEmbedding(trial_id=trial.id, embedding=vector, model_name="mock"),
                CriteriaEmbedding(criteria_id=criterion.id, embedding=vector, model_name="mock"),
            ])
        session.commit()

        class MockEmbedding:
            @staticmethod
            def generate_embedding(_text):
                return vector

        class MockLLM:
            @staticmethod
            def evaluate_eligibility(*, prompt):
                assert "Confirmed NSCLC for hospital B" in prompt
                assert "Confirmed NSCLC for hospital A" not in prompt
                return [EligibilityResponse(
                    eligibility=EligibilityStatus.POSSIBLY_ELIGIBLE,
                    confidence=0.0,
                    trial_ids_evaluated=[str(trial_ids["B"])],
                    summary="Mocked for integration test",
                    reasoning="Mocked response; no live LLM call.",
                )]

        class MockAudit:
            @staticmethod
            def log(**_kwargs):
                return None

        class EmptyCache:
            @staticmethod
            def get(_key):
                return None

            @staticmethod
            def set(**_kwargs):
                return None

        service = MatchingService(
            repository=MatchingRepository(session),
            trial_criteria_repository=TrialCriteriaRepository(session),
            hospital_repository=HospitalRepository(session),
            embedding_service=MockEmbedding(),
            llm_service=MockLLM(),
            audit_service=MockAudit(),
        )
        service.cache = EmptyCache()
        query = "Patient with confirmed NSCLC and reviewed clinical details."
        search = service.find_matching_criteria(query, hospital_b_id)
        assert [str(match.trial_id) for match in search.matches] == [str(trial_ids["B"])]

        evaluated = service.evaluate_eligibility(
            patient_note=query,
            hospital_id=hospital_b_id,
            current_user={
                "sub": str(uuid4()),
                "email": "researcher@example.test",
                "role": "HOSPITAL_ADMIN",
                "hospital_id": str(hospital_b_id),
            },
        )
        assert [trial_id for result in evaluated.results for trial_id in result.trial_ids_evaluated] == [
            str(trial_ids["B"]),
        ]
