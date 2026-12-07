"""
Journey E: Monitoring and Reliability Integration Tests
Tests:
1. Liveness probe (/health) returns 200 healthy
2. Readiness probe (/api/health/ready) evaluates DB, Redis, and pgvector dynamically
3. Dependency failure: Database offline marks readiness DOWN (503)
4. Dependency failure: Redis offline marks readiness DOWN (503)
5. Prometheus instrumentation: /metrics endpoint accessible and exports counters
"""

from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
import redis

from app.api.routes.health import _get_expected_alembic_head
from app.main import app


def _mock_ready_db_connection(mock_connect):
    expected_head = _get_expected_alembic_head()
    mock_conn = MagicMock()
    mock_connect.return_value.__enter__.return_value = mock_conn
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = [expected_head]
    mock_result.scalar_one_or_none.return_value = "0.5.1"
    mock_conn.execute.return_value = mock_result
    return expected_head


def test_journey_e_liveness_endpoint():
    """Liveness probe must return 200 without external dependencies."""
    with TestClient(app) as client:
        res = client.get("/health")
        assert res.status_code == 200
        assert res.json() == {"status": "healthy"}


def test_journey_e_readiness_all_dependencies_up():
    """Readiness probe returns 200 UP when DB (at dynamic Alembic head) and Redis succeed."""
    with patch("app.api.routes.health.engine.connect") as mock_connect, \
         patch("app.api.routes.health.RedisClient.ping") as mock_redis_ping:

        _mock_ready_db_connection(mock_connect)
        mock_redis_ping.return_value = True

        with TestClient(app) as client:
            res = client.get("/api/health/ready")
            assert res.status_code == 200
            data = res.json()
            assert data["status"] == "UP"
            assert data["checks"]["database"] == "UP"
            assert data["checks"]["redis"] == "UP"
            assert data["checks"]["vector_search"] == "UP"


def test_journey_e_readiness_database_failure_degrades_gracefully():
    """Database connection failure sets readiness to 503 DOWN."""
    with patch("app.api.routes.health.engine.connect", side_effect=OperationalError("Connection failed", {}, None)), \
         patch("app.api.routes.health.RedisClient.ping", return_value=True):

        with TestClient(app) as client:
            res = client.get("/api/health/ready")
            assert res.status_code == 503
            data = res.json()
            detail = data.get("detail", data)
            assert detail["status"] == "DOWN"
            assert detail["checks"]["database"] == "DOWN"


def test_journey_e_readiness_redis_failure_degrades_gracefully():
    """Redis connection failure sets readiness to 503 DOWN."""
    with patch("app.api.routes.health.engine.connect") as mock_connect, \
         patch("app.api.routes.health.RedisClient.ping", side_effect=redis.ConnectionError("Redis unreachable")):

        _mock_ready_db_connection(mock_connect)

        with TestClient(app) as client:
            res = client.get("/api/health/ready")
            assert res.status_code == 503
            data = res.json()
            detail = data.get("detail", data)
            assert detail["status"] == "DOWN"
            assert detail["checks"]["redis"] == "DOWN"


def test_journey_e_prometheus_metrics_exposed():
    """Prometheus /metrics endpoint is exposed and exports metrics."""
    with TestClient(app) as client:
        res = client.get("/metrics")
        assert res.status_code == 200
        assert "http_requests_total" in res.text or "medmatch" in res.text or "process_cpu_seconds" in res.text
