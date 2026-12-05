"""Tests for Task 6a HNSW settings, Alembic migration 0010, and repository ef_search gating."""

import importlib.util
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

from app.config.settings import Settings, settings
from app.repositories.matching_repository import MatchingRepository


def _load_migration_0010():
    mig_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "0010_add_hnsw_trial_embeddings.py"
    )
    spec = importlib.util.spec_from_file_location("mig_0010", mig_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def test_hnsw_settings_defaults_and_retrieval_mode_unchanged():
    fresh = Settings()
    assert fresh.RETRIEVAL_MODE == "dense"
    assert fresh.HNSW_M == 16
    assert fresh.HNSW_EF_CONSTRUCTION == 64
    assert fresh.HNSW_EF_SEARCH == 40


def test_migration_0010_uses_configured_hnsw_params_and_revises_0009(monkeypatch):
    mod = _load_migration_0010()
    assert mod.revision == "0010"
    assert mod.down_revision == "0009"

    executed: list[str] = []
    monkeypatch.setattr(mod.op, "execute", lambda sql: executed.append(str(sql)))
    monkeypatch.setattr(settings, "HNSW_M", 24)
    monkeypatch.setattr(settings, "HNSW_EF_CONSTRUCTION", 128)

    mod.upgrade()
    assert len(executed) == 1
    ddl = " ".join(executed[0].split())
    assert "CREATE INDEX IF NOT EXISTS ix_trial_embeddings_embedding_hnsw" in ddl
    assert "ON trial_embeddings USING hnsw (embedding vector_cosine_ops)" in ddl
    assert "WITH (m = 24, ef_construction = 128)" in ddl

    executed.clear()
    mod.downgrade()
    assert executed == ["DROP INDEX IF EXISTS ix_trial_embeddings_embedding_hnsw;"]


def test_find_similar_criteria_unchanged_when_hnsw_absent_and_sets_ef_search_when_present(monkeypatch):
    hospital_id = uuid4()
    query_vec = [0.0] * 384

    # 1. PostgreSQL with HNSW index ABSENT -> executes ONLY the vector search SQL
    db_no_hnsw = Mock()
    db_no_hnsw.bind.dialect.name = "postgresql"
    calls_absent: list[tuple[str, dict]] = []

    def _exec_absent(stmt, params=None):
        sql = str(stmt)
        calls_absent.append((sql, dict(params or {})))
        res = Mock()
        if "pg_indexes" in sql:
            res.scalar.return_value = False
            return res
        res.__iter__ = lambda self=res: iter([])
        return res

    db_no_hnsw.execute.side_effect = _exec_absent
    repo_absent = MatchingRepository(db_no_hnsw)
    repo_absent.find_similar_criteria(embedding=query_vec, hospital_id=hospital_id, limit=10)
    assert all("set_config" not in sql for sql, _ in calls_absent)

    # 2. PostgreSQL with HNSW index PRESENT -> sets transaction-local hnsw.ef_search
    db_with_hnsw = Mock()
    db_with_hnsw.bind.dialect.name = "postgresql"
    calls_present: list[tuple[str, dict]] = []

    def _exec_present(stmt, params=None):
        sql = str(stmt)
        calls_present.append((sql, dict(params or {})))
        res = Mock()
        if "pg_indexes" in sql:
            res.scalar.return_value = True
            return res
        if "set_config" in sql:
            return res
        res.__iter__ = lambda self=res: iter([])
        return res

    db_with_hnsw.execute.side_effect = _exec_present
    monkeypatch.setattr(settings, "HNSW_EF_SEARCH", 120)
    repo_present = MatchingRepository(db_with_hnsw)
    repo_present.find_similar_criteria(embedding=query_vec, hospital_id=hospital_id, limit=10)

    ef_calls = [(sql, p) for sql, p in calls_present if "set_config" in sql]
    assert len(ef_calls) == 1
    assert "hnsw.ef_search" in ef_calls[0][0]
    assert ef_calls[0][1]["ef_search"] == "120"
