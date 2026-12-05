"""Optional PostgreSQL/Redis integration smoke tests using disposable containers."""

import pytest
from uuid import uuid4
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

pytest.importorskip("testcontainers.postgres")
pytest.importorskip("testcontainers.redis")

from testcontainers.postgres import PostgresContainer
from testcontainers.redis import RedisContainer

from app.db.base import Base
import app.models  # noqa: F401 - register all mapped tables before create_all
from app.models.hospital import Hospital
from app.models.patient import Patient
from app.models.patient_note import PatientNote
from app.models.trial import Trial
from app.repositories.match_repository import MatchRepository
from app.repositories.patient_note_repository import PatientNoteRepository
from app.repositories.patient_repository import PatientRepository
from app.repositories.trial_repository import TrialRepository


@pytest.fixture(scope="module")
def services():
    postgres = PostgresContainer("pgvector/pgvector:pg17", driver="psycopg2")
    redis = RedisContainer("redis:8-alpine")
    try:
        postgres.start()
        redis.start()
    except Exception as exc:
        postgres.stop()
        redis.stop()
        pytest.skip(f"Docker-backed integration services unavailable: {type(exc).__name__}")

    engine = create_engine(postgres.get_connection_url())
    with engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(engine)
    try:
        yield engine, redis
    finally:
        engine.dispose()
        redis.stop()
        postgres.stop()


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
    import redis

    from app.cache.redis import RedisClient
    from app.services.task_registry import clear_in_memory_task_tenants, get_task_tenant, record_task_tenant

    client = redis.from_url(redis_container.get_connection_url())
    monkeypatch.setattr(RedisClient, "get_client", staticmethod(lambda: client))
    monkeypatch.setattr("app.services.task_registry.settings.ENVIRONMENT", "production")
    clear_in_memory_task_tenants()
    tenant = "0f0e1f45-b080-4e00-b8aa-f30215170ac0"
    task_id = "container-backed-task"
    record_task_tenant(task_id, tenant)
    assert get_task_tenant(task_id) == tenant
    client.close()
