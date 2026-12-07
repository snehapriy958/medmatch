from typing import Literal
from urllib.parse import quote

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application configuration loaded from environment variables.

    Configuration is validated during application startup so invalid or
    unsafe production settings fail fast instead of causing runtime errors.
    """

    # ==========================================================
    # Application
    # ==========================================================

    APP_NAME: str = Field(
        default="MedMatch AI Service",
        min_length=1,
    )

    APP_VERSION: str = Field(
        default="1.0.0",
        min_length=1,
    )

    ENVIRONMENT: Literal[
        "development",
        "docker",
        "production",
        "testing",
    ] = "development"

    APPLICATION_PROFILE: str | None = None

    ALLOWED_ORIGINS: list[str] = Field(
        default_factory=lambda: [
            "http://localhost",
            "http://localhost:80",
            "http://localhost:5173",
            "http://localhost:5174",
        ]
    )

    TRUSTED_HOSTS: list[str] = Field(
        default_factory=lambda: [
            "localhost",
            "127.0.0.1",
            "testserver",
            "ai-service",
        ]
    )

    REQUEST_TIMEOUT_SECONDS: int = Field(
        default=120,
        ge=1,
        le=600,
    )

    WORKER_TIMEOUT: int = Field(
        default=120,
        ge=1,
        le=3600,
    )

    API_PREFIX: str = "/api"

    API_TITLE: str = "MedMatch AI Service"

    API_DESCRIPTION: str = (
        "AI-powered Clinical Trial Matching Platform"
    )

    TIMEZONE: str = "UTC"

    ALLOWED_UPLOAD_EXTENSIONS: list[str] = Field(
        default_factory=lambda: [
            ".pdf",
        ]
    )

    ENABLE_CACHE: bool = True

    # ==========================================================
    # Rate Limiting
    # ==========================================================

    SEARCH_RATE_LIMIT: str = Field(
        default="30/minute",
        min_length=1,
        description="API rate limit for semantic search.",
    )

    EVALUATE_RATE_LIMIT: str = Field(
        default="20/minute",
        min_length=1,
        description="API rate limit for eligibility evaluation.",
    )

    # ==========================================================
    # Database
    # ==========================================================

    DATABASE_URL: str = Field(
        min_length=1,
    )

    DB_POOL_SIZE: int = Field(
        default=10,
        ge=1,
        le=100,
    )

    DB_MAX_OVERFLOW: int = Field(
        default=20,
        ge=0,
        le=200,
    )

    DB_POOL_TIMEOUT: int = Field(
        default=30,
        ge=1,
        le=300,
    )

    # ==========================================================
    # Uploads
    # ==========================================================

    UPLOAD_DIR: str = Field(
        default="uploads",
        min_length=1,
    )

    MAX_UPLOAD_SIZE_MB: int = Field(
        default=20,
        ge=1,
        le=500,
    )

    # ==========================================================
    # JWT Security
    # ==========================================================

    JWT_PUBLIC_KEY_PATH: str = Field(
        default="keys/public_key.pem",
        min_length=1,
    )

    JWT_ALGORITHM: Literal[
        "RS256",
    ] = "RS256"

    # ==========================================================
    # Gemini / LLM
    # ==========================================================

    GOOGLE_API_KEY: str | None = Field(
        default=None,
    )

    LLM_MODEL: str = Field(
        default="gemini-2.5-flash",
        min_length=1,
    )

    LLM_TIMEOUT_SECONDS: int = Field(
        default=60,
        ge=1,
        le=300,
    )

    LLM_MAX_RETRIES: int = Field(
        default=3,
        ge=1,
        le=10,
    )

    # ==========================================================
    # Embeddings / Retrieval
    # ==========================================================

    TOP_K_RESULTS: int = Field(
        default=5,
        ge=1,
        le=100,
    )

    SIMILARITY_THRESHOLD: float = Field(
        default=0.75,
        ge=0.0,
        le=2.0,
        description=(
            "Maximum cosine distance accepted "
            "for vector similarity search."
        ),
    )

    RETRIEVAL_MODE: Literal["dense", "hybrid"] = Field(
        default="dense",
        description=(
            "Stage-1 clinical trial retrieval strategy: 'dense' (default) "
            "or 'hybrid' (dense + Postgres tsvector fused with RRF k=60)."
        ),
    )

    EVIDENCE_GROUNDING_PROMPT_ENABLED: bool = Field(
        default=False,
        description="Ask the eligibility model for criterion-level source quotes when explicitly enabled.",
    )

    EVIDENCE_MIN_QUOTE_LENGTH: int = Field(
        default=20,
        ge=1,
        description="Minimum normalized character length for grounded evidence quotes.",
    )

    HNSW_M: int = Field(
        default=16,
        ge=4,
        le=128,
        description="pgvector HNSW graph max connections per layer (m).",
    )

    HNSW_EF_CONSTRUCTION: int = Field(
        default=64,
        ge=8,
        le=512,
        description="pgvector HNSW index build candidate list size (ef_construction).",
    )

    HNSW_EF_SEARCH: int = Field(
        default=100,
        ge=1,
        le=1000,
        description="pgvector HNSW runtime query search list size (hnsw.ef_search).",
    )

    HNSW_ITERATIVE_SCAN: Literal["off", "relaxed_order", "strict_order"] = Field(
        default="relaxed_order",
        description=(
            "pgvector >= 0.8.0 hnsw.iterative_scan mode applied transaction-locally "
            "for HNSW queries filtered by hospital_id."
        ),
    )

    ENABLE_MEDCPT: bool = Field(
        default=False,
        description=(
            "Enable biomedical MedCPT bi-encoder for dense retrieval."
        ),
    )

    MEDCPT_QUERY_ENCODER: str = Field(
        default="ncbi/MedCPT-Query-Encoder",
        min_length=1,
    )

    MEDCPT_ARTICLE_ENCODER: str = Field(
        default="ncbi/MedCPT-Article-Encoder",
        min_length=1,
    )

    # ==========================================================
    # Redis
    # ==========================================================

    REDIS_URL: str = Field(
        default="redis://redis:6379/0",
        min_length=1,
    )

    REDIS_HOST: str = Field(
        default="redis",
        min_length=1,
    )

    REDIS_PORT: int = Field(
        default=6379,
        ge=1,
        le=65535,
    )

    REDIS_DB: int = Field(
        default=0,
        ge=0,
        le=15,
    )

    REDIS_PASSWORD: str | None = None

    # ==========================================================
    # Celery
    # ==========================================================

    CELERY_BROKER_URL: str = Field(
        default="redis://redis:6379/0",
        min_length=1,
    )

    CELERY_RESULT_BACKEND: str = Field(
        default="redis://redis:6379/1",
        min_length=1,
    )

    CELERY_CONCURRENCY: int = Field(
        default=2,
        ge=1,
        le=32,
    )

    CELERY_TASK_TIME_LIMIT: int = Field(
        default=300,
        ge=1,
        le=3600,
    )

    # ==========================================================
    # Cache
    # ==========================================================

    EMBEDDING_CACHE_TTL: int = Field(
        default=60 * 60 * 24 * 7,
        ge=0,
    )

    RETRIEVAL_CACHE_TTL: int = Field(
        default=60 * 60,
        ge=0,
    )

    LLM_CACHE_TTL: int = Field(
        default=60 * 30,
        ge=0,
    )

    # ==========================================================
    # Logging
    # ==========================================================

    LOG_LEVEL: Literal[
        "DEBUG",
        "INFO",
        "WARNING",
        "ERROR",
        "CRITICAL",
    ] = "INFO"

    # ==========================================================
    # API / Swagger / Metrics
    # ==========================================================

    ENABLE_DOCS: bool = True

    ENABLE_OPENAPI: bool = True

    ENABLE_METRICS: bool = True

    @property
    def is_production(self) -> bool:
        """Return True when running under the production environment or profile."""
        return (
            self.ENVIRONMENT == "production"
            or (
                self.APPLICATION_PROFILE is not None
                and self.APPLICATION_PROFILE.lower() == "production"
            )
        )

    # ==========================================================
    # Pydantic Settings Configuration
    # ==========================================================

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # ==========================================================
    # Validators
    # ==========================================================

    @field_validator(
        "ALLOWED_UPLOAD_EXTENSIONS",
    )
    @classmethod
    def validate_upload_extensions(
        cls,
        extensions: list[str],
    ) -> list[str]:
        """
        Ensure every configured upload extension starts with a dot
        and is normalized to lowercase.
        """

        normalized_extensions = [
            extension.strip().lower()
            for extension in extensions
            if extension.strip()
        ]

        if not normalized_extensions:
            raise ValueError(
                "At least one upload extension must be configured."
            )

        invalid_extensions = [
            extension
            for extension in normalized_extensions
            if not extension.startswith(".")
        ]

        if invalid_extensions:
            raise ValueError(
                "Upload extensions must start with '.'."
            )

        return normalized_extensions

    @field_validator(
        "ALLOWED_ORIGINS",
    )
    @classmethod
    def validate_allowed_origins(
        cls,
        origins: list[str],
    ) -> list[str]:
        """
        Normalize configured CORS origins and reject empty values.
        """

        normalized_origins = [
            origin.strip().rstrip("/")
            for origin in origins
            if origin.strip()
        ]

        if not normalized_origins:
            raise ValueError(
                "At least one allowed origin must be configured."
            )

        return normalized_origins

    @field_validator(
        "TRUSTED_HOSTS",
    )
    @classmethod
    def validate_trusted_hosts(
        cls,
        hosts: list[str],
    ) -> list[str]:
        """
        Normalize configured trusted hosts.
        """

        normalized_hosts = [
            host.strip()
            for host in hosts
            if host.strip()
        ]

        if not normalized_hosts:
            raise ValueError(
                "At least one trusted host must be configured."
            )

        return normalized_hosts

    @field_validator(
        "GOOGLE_API_KEY",
        mode="before",
    )
    @classmethod
    def normalize_google_api_key(
        cls,
        value: str | None,
    ) -> str | None:
        """
        Normalize blank or whitespace-only GOOGLE_API_KEY values to None
        so non-production startup and non-LLM workflows do not fail.
        """
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value

    @model_validator(
        mode="after",
    )
    def validate_production_configuration(
        self,
    ) -> "Settings":
        """
        Apply additional safety checks when running in production.
        """
        if self.is_production:

            if "*" in self.TRUSTED_HOSTS:
                raise ValueError(
                    "TRUSTED_HOSTS must not contain '*' "
                    "in production."
                )

            if not self.GOOGLE_API_KEY or not self.GOOGLE_API_KEY.strip():
                raise ValueError(
                    "GOOGLE_API_KEY must be configured "
                    "in production."
                )

            if not self.REDIS_PASSWORD or not self.REDIS_PASSWORD.strip():
                raise ValueError(
                    "REDIS_PASSWORD must be configured "
                    "in production."
                )

            if self.LOG_LEVEL == "DEBUG":
                raise ValueError(
                    "LOG_LEVEL must not be DEBUG "
                    "in production."
                )

        return self

    @model_validator(
        mode="after",
    )
    def configure_redis_authentication(
        self,
    ) -> "Settings":
        """
        Ensure Redis URLs incorporate authentication if REDIS_PASSWORD is provided.
        """
        if self.REDIS_PASSWORD:
            pw = self.REDIS_PASSWORD.strip()
            if pw:
                encoded_pw = quote(pw, safe="")
                if "redis://" in self.REDIS_URL and "@" not in self.REDIS_URL:
                    self.REDIS_URL = self.REDIS_URL.replace("redis://", f"redis://:{encoded_pw}@")
                if "redis://" in self.CELERY_BROKER_URL and "@" not in self.CELERY_BROKER_URL:
                    self.CELERY_BROKER_URL = self.CELERY_BROKER_URL.replace("redis://", f"redis://:{encoded_pw}@")
                if "redis://" in self.CELERY_RESULT_BACKEND and "@" not in self.CELERY_RESULT_BACKEND:
                    self.CELERY_RESULT_BACKEND = self.CELERY_RESULT_BACKEND.replace("redis://", f"redis://:{encoded_pw}@")
        return self

settings = Settings()
