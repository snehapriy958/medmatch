import os
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.api.routes.health import _get_expected_alembic_head, readiness
from app.config.settings import settings


class TestHealthReadiness(unittest.TestCase):
    def test_expected_alembic_head_matches_actual_head(self):
        """Verify dynamic Alembic head resolution matches the current single head revision."""
        self.assertEqual(_get_expected_alembic_head(), "0010")

    def test_readiness_no_disk_churn(self):
        """Verify readiness probe verifies upload directory without creating temporary files."""
        upload_path = Path(settings.UPLOAD_DIR)
        upload_path.mkdir(parents=True, exist_ok=True)
        files_before = set(upload_path.iterdir())
        expected_head = _get_expected_alembic_head()

        mock_conn = MagicMock()
        mock_conn.execute.return_value.scalars.return_value.all.return_value = [
            expected_head,
        ]
        mock_conn.execute.return_value.scalar_one_or_none.return_value = "0.8.0"

        with patch("app.api.routes.health.engine.connect") as mock_connect, \
             patch("app.api.routes.health.RedisClient.ping") as mock_ping:
            mock_connect.return_value.__enter__.return_value = mock_conn

            response = readiness()

            self.assertEqual(response["status"], "UP")
            self.assertEqual(response["checks"]["uploads"], "UP")
            self.assertEqual(response["checks"]["database"], "UP")
            self.assertEqual(response["checks"]["redis"], "UP")
            self.assertEqual(response["checks"]["vector_search"], "UP")

        files_after = set(upload_path.iterdir())
        self.assertEqual(
            files_before,
            files_after,
            "Readiness probe should not create or delete files in the upload directory",
        )
        self.assertFalse(
            (upload_path / ".readiness_check.tmp").exists(),
            ".readiness_check.tmp must not exist",
        )

    def test_readiness_fails_when_upload_dir_not_writable(self):
        """Verify readiness fails with 503 when upload directory lacks write permission."""
        expected_head = _get_expected_alembic_head()
        mock_conn = MagicMock()
        mock_conn.execute.return_value.scalars.return_value.all.return_value = [
            expected_head,
        ]
        mock_conn.execute.return_value.scalar_one_or_none.return_value = "0.8.0"

        with patch("app.api.routes.health.engine.connect") as mock_connect, \
             patch("app.api.routes.health.RedisClient.ping"), \
             patch("os.access", side_effect=lambda _path, mode: mode != os.W_OK):
            mock_connect.return_value.__enter__.return_value = mock_conn

            with self.assertRaises(HTTPException) as ctx:
                readiness()

            self.assertEqual(ctx.exception.status_code, 503)
            self.assertEqual(ctx.exception.detail["checks"]["uploads"], "DOWN")

    def test_readiness_fails_when_alembic_head_outdated(self):
        """Verify readiness returns 503 when database alembic_version is behind head."""
        mock_conn = MagicMock()
        mock_conn.execute.return_value.scalars.return_value.all.return_value = ["0008"]

        with patch("app.api.routes.health.engine.connect") as mock_connect:
            mock_connect.return_value.__enter__.return_value = mock_conn

            with self.assertRaises(HTTPException) as ctx:
                readiness()

            self.assertEqual(ctx.exception.status_code, 503)
            self.assertEqual(ctx.exception.detail["checks"]["database"], "DOWN")

    def test_readiness_fails_when_database_unavailable(self):
        """Verify readiness returns 503 when database connection fails."""
        with patch(
            "app.api.routes.health.engine.connect",
            side_effect=RuntimeError("connection refused"),
        ):
            with self.assertRaises(HTTPException) as ctx:
                readiness()

            self.assertEqual(ctx.exception.status_code, 503)
            self.assertEqual(ctx.exception.detail["checks"]["database"], "DOWN")

    def test_readiness_fails_when_multiple_db_heads_present(self):
        """Verify readiness returns 503 when alembic_version contains multiple revisions."""
        mock_conn = MagicMock()
        mock_conn.execute.return_value.scalars.return_value.all.return_value = [
            "0010",
            "0009",
        ]

        with patch("app.api.routes.health.engine.connect") as mock_connect:
            mock_connect.return_value.__enter__.return_value = mock_conn

            with self.assertRaises(HTTPException) as ctx:
                readiness()

            self.assertEqual(ctx.exception.status_code, 503)
            self.assertEqual(ctx.exception.detail["checks"]["database"], "DOWN")

    def test_readiness_fails_when_multiple_local_script_heads_exist(self):
        """Verify readiness returns 503 when local Alembic scripts have multiple heads."""
        mock_conn = MagicMock()

        with patch("app.api.routes.health.engine.connect") as mock_connect, \
             patch("app.api.routes.health.ScriptDirectory.from_config") as mock_script_dir:
            mock_connect.return_value.__enter__.return_value = mock_conn
            mock_script_dir.return_value.get_heads.return_value = ["0010", "0011"]

            with self.assertRaises(HTTPException) as ctx:
                readiness()

            self.assertEqual(ctx.exception.status_code, 503)
            self.assertEqual(ctx.exception.detail["checks"]["database"], "DOWN")

    def test_readiness_fails_when_vector_extension_missing(self):
        """Verify readiness returns 503 when pgvector extension is not installed."""
        expected_head = _get_expected_alembic_head()
        mock_conn = MagicMock()
        mock_conn.execute.return_value.scalars.return_value.all.return_value = [
            expected_head,
        ]
        mock_conn.execute.return_value.scalar_one_or_none.return_value = None

        with patch("app.api.routes.health.engine.connect") as mock_connect, \
             patch("app.api.routes.health.RedisClient.ping"):
            mock_connect.return_value.__enter__.return_value = mock_conn

            with self.assertRaises(HTTPException) as ctx:
                readiness()

            self.assertEqual(ctx.exception.status_code, 503)
            self.assertEqual(ctx.exception.detail["checks"]["vector_search"], "DOWN")


if __name__ == "__main__":
    unittest.main()
