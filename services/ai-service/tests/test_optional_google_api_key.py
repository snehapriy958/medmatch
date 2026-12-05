"""GOOGLE_API_KEY is optional until a feature requests the LLM."""

from app.config.settings import Settings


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
