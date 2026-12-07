from datetime import UTC, datetime
import os
from pathlib import Path
from typing import Any

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)
from sqlalchemy import text

from app.api.deps import get_current_user
from app.cache.redis import RedisClient
from app.config.settings import settings
from app.db.database import engine


router = APIRouter(
    prefix=settings.API_PREFIX,
    tags=["Health"],
)


def _timestamp() -> str:
    """
    Return the current timestamp in UTC.
    """

    return datetime.now(UTC).isoformat()


def _get_expected_alembic_head() -> str:
    """
    Derive the expected single Alembic head revision from migration metadata.
    """
    ai_service_root = Path(__file__).resolve().parents[3]
    alembic_ini_path = ai_service_root / "alembic.ini"
    alembic_dir_path = ai_service_root / "alembic"

    if alembic_ini_path.is_file():
        alembic_cfg = Config(str(alembic_ini_path))
    elif alembic_dir_path.is_dir():
        alembic_cfg = Config()
    else:
        raise RuntimeError(
            f"Alembic migration metadata not found under '{ai_service_root}'."
        )

    if not alembic_cfg.get_main_option("script_location"):
        alembic_cfg.set_main_option("script_location", str(alembic_dir_path))

    heads = ScriptDirectory.from_config(alembic_cfg).get_heads()
    if len(heads) != 1:
        raise RuntimeError(
            f"Expected exactly one Alembic head revision, found {len(heads)}: {heads}"
        )

    return heads[0]


def _readiness_response(
    checks: dict[str, str],
    is_ready: bool,
) -> dict[str, Any]:
    """
    Build a consistent readiness response.
    """

    return {
        "status": "UP" if is_ready else "DOWN",
        "service": settings.APP_NAME,
        "checks": checks,
        "timestamp": _timestamp(),
    }


@router.get("/")
def root() -> dict[str, str]:
    """
    Basic service endpoint.
    """

    return {
        "message": "MedMatch AI Service is running",
    }


@router.get("/health")
def health() -> dict[str, Any]:
    """
    General health endpoint.

    Indicates that the API application is responding.
    """

    return {
        "status": "UP",
        "service": settings.APP_NAME,
        "timestamp": _timestamp(),
    }


@router.get("/health/live")
def liveness() -> dict[str, Any]:
    """
    Kubernetes liveness probe.

    This endpoint intentionally performs no external dependency checks.
    A successful response means that the API process is alive.
    """

    return {
        "status": "UP",
        "service": settings.APP_NAME,
        "timestamp": _timestamp(),
    }


@router.get("/health/ready")
def readiness() -> dict[str, Any]:
    """
    Kubernetes readiness probe.

    Verifies that required dependencies are available:

    - PostgreSQL connectivity
    - Upload directory availability
    - Redis connectivity
    - pgvector extension availability

    Returns HTTP 503 when the service is not ready so Kubernetes
    can remove the pod from service traffic.
    """

    checks: dict[str, str] = {}

    #
    # PostgreSQL & Migration Schema
    #
    try:
        with engine.connect() as connection:
            connection.execute(
                text("SELECT 1")
            )

            # Secondary readiness check: verify database schema is at expected Alembic head
            expected_head = _get_expected_alembic_head()
            versions = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalars().all()

            if len(versions) != 1 or versions[0] != expected_head:
                raise RuntimeError(
                    f"Alembic migration version mismatch: expected [{expected_head}], found {versions}"
                )

        checks["database"] = "UP"

    except Exception:
        checks["database"] = "DOWN"

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=_readiness_response(
                checks=checks,
                is_ready=False,
            ),
        )

    #
    # Upload directory
    #
    try:
        upload_dir = Path(settings.UPLOAD_DIR)

        upload_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        if not upload_dir.is_dir():
            raise RuntimeError(
                "Upload path is not a directory."
            )

        if not os.access(upload_dir, os.W_OK):
            raise PermissionError(
                f"Upload directory '{upload_dir}' is not writable."
            )

        checks["uploads"] = "UP"

    except Exception:
        checks["uploads"] = "DOWN"

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=_readiness_response(
                checks=checks,
                is_ready=False,
            ),
        )

    #
    # Redis
    #
    try:
        RedisClient.ping()

        checks["redis"] = "UP"

    except Exception:
        checks["redis"] = "DOWN"

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=_readiness_response(
                checks=checks,
                is_ready=False,
            ),
        )

    #
    # pgvector
    #
    try:
        with engine.connect() as connection:

            extension = connection.execute(
                text(
                    """
                    SELECT extversion
                    FROM pg_extension
                    WHERE extname = 'vector'
                    """
                )
            ).scalar_one_or_none()

            if extension is None:
                raise RuntimeError(
                    "pgvector extension is not installed."
                )

            connection.execute(
                text(
                    """
                    SELECT '[0.1,0.2,0.3]'::vector
                    <=> '[0.1,0.2,0.3]'::vector
                    """
                )
            )

        checks["vector_search"] = "UP"

    except Exception:
        checks["vector_search"] = "DOWN"

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=_readiness_response(
                checks=checks,
                is_ready=False,
            ),
        )

    return _readiness_response(
        checks=checks,
        is_ready=True,
    )


@router.get("/db-check")
def db_check() -> dict[str, str]:
    """
    Simple PostgreSQL connectivity check.
    Disabled in production where /api/health/ready serves authenticated-free K8s probes.
    """
    if settings.is_production:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Not found",
        )

    try:
        with engine.connect() as connection:
            connection.execute(
                text("SELECT 1")
            )

        return {
            "database": "connected",
        }

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable",
        ) from exc


@router.get("/profile")
def get_profile(
    current_user: dict[str, Any] = Depends(
        get_current_user
    ),
) -> dict[str, Any]:
    """
    Protected endpoint.

    Returns authenticated user's JWT claims.
    """

    return {
        "message": "Authentication successful",
        "user": current_user,
    }