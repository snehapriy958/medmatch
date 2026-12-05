"""The demo seeder bootstraps its admin only in a local non-production environment."""

import importlib.util
from pathlib import Path
from unittest.mock import patch

import pytest

_seed_path = Path(__file__).resolve().parents[3] / "scripts" / "seed_demo_data.py"
_spec = importlib.util.spec_from_file_location("seed_demo_data", _seed_path)
assert _spec is not None and _spec.loader is not None
seed_demo_data = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(seed_demo_data)


def test_demo_admin_bootstrap_is_refused_in_production(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")

    with patch.object(seed_demo_data.subprocess, "run") as run:
        with pytest.raises(RuntimeError, match="ENVIRONMENT=development"):
            seed_demo_data.bootstrap_demo_admin()

    run.assert_not_called()


def test_demo_admin_bootstrap_creates_local_hospital_and_system_admin(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "development")

    with patch.object(seed_demo_data.subprocess, "run") as run:
        seed_demo_data.bootstrap_demo_admin()

    command = run.call_args.args[0]
    sql = command[-1]
    assert command[:6] == [
        "docker",
        "compose",
        "-p",
        seed_demo_data._compose_project_name(),
        "exec",
        "-T",
    ]
    assert "INSERT INTO hospitals" in sql
    assert "'HOSP001'" in sql
    assert "demo-contact-001@example.com" in sql
    assert "crypt('password123', gen_salt('bf'))" in sql
    assert "roles.name = 'SYSTEM_ADMIN'" in sql
    assert "ON CONFLICT (email) DO NOTHING" in sql
    run.assert_called_once()
