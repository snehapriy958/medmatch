"""GOOGLE_API_KEY is optional until a feature requests the LLM."""

from unittest.mock import patch

import pytest

from app.config.settings import Settings
from app.config import llm as llm_config
from app.exceptions.llm import LLMConfigurationError
from app.services.llm_service import LLMService

def _settings(**overrides) -> Settings:
    return Settings(
        _env_file=None,
        DATABASE_URL="postgresql://postgres:postgres@localhost:5432/medmatch",
        **overrides,
    )


def test_google_api_key_is_optional_and_empty_is_accepted(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    assert _settings().GOOGLE_API_KEY is None
    assert _settings(GOOGLE_API_KEY="").GOOGLE_API_KEY == ""


def test_production_settings_do_not_require_google_api_key(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    settings = _settings(
        ENVIRONMENT="production",
        TRUSTED_HOSTS=["medmatch.internal"],
        REDIS_PASSWORD="strong_prod_password",
    )

    assert settings.GOOGLE_API_KEY is None


def test_llm_service_defers_missing_key_error_until_an_llm_operation(monkeypatch):
    monkeypatch.setattr(llm_config, "_client", None)
    monkeypatch.setattr(llm_config.settings, "GOOGLE_API_KEY", None)

    with patch("app.services.llm_service.get_llm", wraps=llm_config.get_llm) as client_factory:
        service = LLMService()
        client_factory.assert_not_called()

        with pytest.raises(
            LLMConfigurationError,
            match="GOOGLE_API_KEY is not configured",
        ):
            service._generate_raw_json("A prompt that requires Gemini")

        client_factory.assert_called_once()
