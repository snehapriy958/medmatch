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
    assert fresh.HNSW_EF_SEARCH == 100
    assert fresh.HNSW_ITERATIVE_SCAN == "relaxed_order"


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


def test_find_similar_criteria_issues_iterative_scan_and_clamps_ef_search_to_limit(monkeypatch):
    hospital_id = uuid4()
    query_vec = [0.0] * 384

    def _run_with_mock(*, extversion: str | None, ef_cfg: int, iter_cfg: str, limit: int, has_hospital: bool = True):
        db = Mock()
        db.bind.dialect.name = "postgresql"
        calls: list[tuple[str, dict]] = []

        def _exec(stmt, params=None):
            sql = str(stmt)
            calls.append((sql, dict(params or {})))
            res = Mock()
            if "pg_indexes" in sql:
                res.scalar.return_value = True
                return res
            if "pg_extension" in sql:
                res.scalar.return_value = extversion
                return res
            if "set_config" in sql:
                return res
            res.__iter__ = lambda self=res: iter([])
            return res

        db.execute.side_effect = _exec
        monkeypatch.setattr(settings, "HNSW_EF_SEARCH", ef_cfg)
        monkeypatch.setattr(settings, "HNSW_ITERATIVE_SCAN", iter_cfg)
        repo = MatchingRepository(db)
        if has_hospital:
            repo.find_similar_criteria(embedding=query_vec, hospital_id=hospital_id, limit=limit)
        else:
            repo._maybe_apply_hnsw_search_settings(limit=limit, has_hospital_filter=False)
        return [
            (sql, params)
            for sql, params in calls
            if "set_config" in sql
        ]

    # 1. pgvector 0.8.5 with hospital_id filter -> sets both hnsw.ef_search and hnsw.iterative_scan
    set_calls = _run_with_mock(extversion="0.8.5", ef_cfg=100, iter_cfg="relaxed_order", limit=20)
    assert len(set_calls) == 2
    assert "hnsw.ef_search" in set_calls[0][0]
    assert set_calls[0][1]["ef_search"] == "100"
    assert "hnsw.iterative_scan" in set_calls[1][0]
    assert set_calls[1][1]["iterative_scan"] == "relaxed_order"

    # 2. ef_search configured below limit -> raised to >= limit
    set_calls_clamped = _run_with_mock(extversion="0.8.5", ef_cfg=25, iter_cfg="relaxed_order", limit=80)
    assert set_calls_clamped[0][1]["ef_search"] == "80"
    assert int(set_calls_clamped[0][1]["ef_search"]) >= 80
    assert set_calls_clamped[1][1]["iterative_scan"] == "relaxed_order"

    # 3. pgvector < 0.8.0 -> skips hnsw.iterative_scan cleanly
    set_calls_old = _run_with_mock(extversion="0.7.4", ef_cfg=100, iter_cfg="relaxed_order", limit=50)
    assert len(set_calls_old) == 1
    assert set_calls_old[0][1]["ef_search"] == "100"

    # 4. Without hospital_id filter -> skips hnsw.iterative_scan cleanly
    set_calls_no_hosp = _run_with_mock(
        extversion="0.8.5", ef_cfg=100, iter_cfg="relaxed_order", limit=50, has_hospital=False
    )
    assert len(set_calls_no_hosp) == 1
    assert set_calls_no_hosp[0][1]["ef_search"] == "100"
