from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.api.routes.health import _get_expected_alembic_head
from app.main import app


def test_health_endpoint_returns_healthy():
    with TestClient(app) as client:

        response = client.get(
            "/health"
        )

    assert response.status_code == 200

    assert response.json() == {
        "status": "healthy"
    }


def test_health_endpoint_returns_json():
    with TestClient(app) as client:

        response = client.get(
            "/health"
        )

    assert (
        response.headers[
            "content-type"
        ].startswith(
            "application/json"
        )
    )


def test_readiness_matching_migration_head_marks_database_up():
    """
    1. Migration head matches expected dynamic Alembic head:
       Readiness reports database check as UP.
    """
    expected_head = _get_expected_alembic_head()

    with patch("app.api.routes.health.engine.connect") as mock_connect, \
         patch("app.api.routes.health.RedisClient.ping") as mock_redis_ping:

        mock_conn = MagicMock()
        mock_connect.return_value.__enter__.return_value = mock_conn

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [expected_head]
        mock_result.scalar_one_or_none.return_value = "0.5.1"
        mock_conn.execute.return_value = mock_result
        mock_redis_ping.return_value = True

        with TestClient(app) as client:
            response = client.get("/api/health/ready")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "UP"
        assert data["checks"]["database"] == "UP"


def test_readiness_mismatched_migration_head_marks_database_down():
    """
    2. Migration head does NOT match (e.g. outdated revision):
       Readiness marks database as DOWN and returns 503.
    """
    with patch("app.api.routes.health.engine.connect") as mock_connect:
        mock_conn = MagicMock()
        mock_connect.return_value.__enter__.return_value = mock_conn

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = ["0008"]
        mock_conn.execute.return_value = mock_result

        with TestClient(app) as client:
            response = client.get("/api/health/ready")

        assert response.status_code == 503
        data = response.json()
        assert "detail" in data
        assert data["detail"]["status"] == "DOWN"
        assert data["detail"]["checks"]["database"] == "DOWN"


def test_readiness_missing_migration_head_marks_database_down():
    """
    2b. Migration head is empty (empty alembic_version table):
        Readiness marks database as DOWN and returns 503.
    """
    with patch("app.api.routes.health.engine.connect") as mock_connect:
        mock_conn = MagicMock()
        mock_connect.return_value.__enter__.return_value = mock_conn

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_conn.execute.return_value = mock_result

        with TestClient(app) as client:
            response = client.get("/api/health/ready")

        assert response.status_code == 503
        data = response.json()
        assert "detail" in data
        assert data["detail"]["status"] == "DOWN"
        assert data["detail"]["checks"]["database"] == "DOWN"


def test_readiness_table_unavailable_marks_database_down():
    """
    3. alembic_version table or database query unavailable:
       Readiness fails safely, marks database as DOWN, and returns 503.
    """
    with patch("app.api.routes.health.engine.connect") as mock_connect:
        mock_conn = MagicMock()
        mock_connect.return_value.__enter__.return_value = mock_conn
        mock_conn.execute.side_effect = Exception("relation alembic_version does not exist")

        with TestClient(app) as client:
            response = client.get("/api/health/ready")

        assert response.status_code == 503
        data = response.json()
        assert "detail" in data
        assert data["detail"]["status"] == "DOWN"
        assert data["detail"]["checks"]["database"] == "DOWN"


def test_db_check_hidden_in_production_environment(monkeypatch):
    """Unauthenticated /api/db-check returns 404 when ENVIRONMENT=production."""
    from app.config.settings import settings

    monkeypatch.setattr(settings, "ENVIRONMENT", "production")

    with TestClient(app) as client:
        db_check_resp = client.get("/api/db-check")
        health_resp = client.get("/health")

    assert db_check_resp.status_code == 404
    assert health_resp.status_code == 200