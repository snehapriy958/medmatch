"""Tests for optional non-production GOOGLE_API_KEY and lazy LLM initialization."""

from uuid import uuid4
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.api.deps import (
    get_current_hospital_id,
    get_current_user,
    get_matching_service,
)
from app.config import llm as llm_config
from app.config.settings import Settings, settings
from app.exceptions.llm import LLMConfigurationError
from app.main import app
from app.services.llm_service import LLMService


def test_google_api_key_unset_allowed_in_non_production(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("APPLICATION_PROFILE", raising=False)

    cfg = Settings(
        _env_file=None,
        DATABASE_URL="postgresql://postgres:postgres@localhost:5432/medmatch",
    )
    assert cfg.GOOGLE_API_KEY is None


@pytest.mark.parametrize("raw_value", ["", "   "])
def test_google_api_key_blank_normalizes_to_none_in_non_production(
    monkeypatch, raw_value
):
    monkeypatch.setenv("GOOGLE_API_KEY", raw_value)
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("APPLICATION_PROFILE", raising=False)

    cfg = Settings(
        _env_file=None,
        DATABASE_URL="postgresql://postgres:postgres@localhost:5432/medmatch",
    )
    assert cfg.GOOGLE_API_KEY is None


def test_google_api_key_configured_value_preserved(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test-synthetic-ci-key-12345")
    cfg = Settings(
        _env_file=None,
        DATABASE_URL="postgresql://postgres:postgres@localhost:5432/medmatch",
    )
    assert cfg.GOOGLE_API_KEY == "test-synthetic-ci-key-12345"


@pytest.mark.parametrize(
    "profile_kwargs",
    [
        {"ENVIRONMENT": "production"},
        {"APPLICATION_PROFILE": "production"},
    ],
)
@pytest.mark.parametrize("api_key", [None, "", "   "])
def test_google_api_key_required_in_production(
    monkeypatch, profile_kwargs, api_key
):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("APPLICATION_PROFILE", raising=False)

    with pytest.raises(ValidationError, match="GOOGLE_API_KEY"):
        Settings(
            _env_file=None,
            DATABASE_URL="postgresql://postgres:postgres@localhost:5432/medmatch",
            TRUSTED_HOSTS=["localhost"],
            REDIS_PASSWORD="synthetic-redis-password",
            GOOGLE_API_KEY=api_key,
            **profile_kwargs,
        )


def test_llm_service_init_is_lazy_and_invocation_fails_safely(monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_API_KEY", None)
    monkeypatch.setattr(llm_config, "_client", None)

    service = LLMService()

    with pytest.raises(LLMConfigurationError, match="GOOGLE_API_KEY is not configured"):
        service._generate_raw_json("Test prompt without API key")


def test_evaluate_endpoint_returns_503_when_llm_unconfigured():
    hospital_id = uuid4()
    mock_matching = MagicMock()
    mock_matching.evaluate_eligibility.side_effect = LLMConfigurationError(
        "GOOGLE_API_KEY is not configured."
    )

    app.dependency_overrides[get_current_user] = lambda: {
        "sub": "doc-1",
        "email": "doc@hospital.test",
        "role": "PHYSICIAN",
        "hospital_id": str(hospital_id),
    }
    app.dependency_overrides[get_current_hospital_id] = lambda: hospital_id
    app.dependency_overrides[get_matching_service] = lambda: mock_matching

    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/matching/evaluate",
                json={"patient_note": "54-year-old male with Stage II colon cancer and ECOG 0."},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    payload = response.json()
    assert payload["error"] == "LLMConfigurationError"
    assert payload["status_code"] == 503
