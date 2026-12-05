"""The first vector-column migration provisions pgvector on fresh databases."""

import importlib.util
from pathlib import Path
from unittest.mock import Mock


def _load_migration():
    path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "0005_create_criteria_embeddings_table.py"
    )
    spec = importlib.util.spec_from_file_location("mig_0005", path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


def test_0005_creates_vector_extension_before_first_vector_table(monkeypatch):
    migration = _load_migration()
    operations = []
    monkeypatch.setattr(migration.op, "execute", lambda sql: operations.append(("execute", str(sql))))
    monkeypatch.setattr(migration.op, "create_table", lambda *args, **kwargs: operations.append(("create_table", args[0])))
    monkeypatch.setattr(migration.op, "create_index", Mock())
    monkeypatch.setattr(migration.op, "f", lambda name: name)

    migration.upgrade()

    assert operations[0] == ("execute", "CREATE EXTENSION IF NOT EXISTS vector")
    assert operations[1] == ("create_table", "criteria_embeddings")


def test_0005_downgrade_keeps_shared_vector_extension(monkeypatch):
    migration = _load_migration()
    sql_statements = []
    monkeypatch.setattr(migration.op, "drop_index", Mock())
    monkeypatch.setattr(migration.op, "drop_table", Mock())
    monkeypatch.setattr(migration.op, "execute", lambda sql: sql_statements.append(str(sql)))
    monkeypatch.setattr(migration.op, "f", lambda name: name)

    migration.downgrade()

    assert not any("DROP EXTENSION" in statement.upper() for statement in sql_statements)
