"""Environment-driven application configuration (SRS §6.2, SEC-05)."""

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_FALLBACK_JWT_SECRET = "dev-only-insecure-jwt-secret-key"  # noqa: S105
_DEV_FALLBACK_TOKEN_KEK = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="  # noqa: S105


class Settings(BaseSettings):
    """Typed application settings loaded from environment variables."""

    app_name: str = "LIFEOS Backend"
    app_version: str = "0.3.0"
    app_env: Literal["development", "test", "staging", "production"] = "development"

    database_url: str = "postgresql+asyncpg://lifeos:lifeos_dev_password@localhost:5432/lifeos"
    database_echo: bool = False
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret_key: SecretStr = SecretStr(_DEV_FALLBACK_JWT_SECRET)
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "lifeos-api"
    jwt_audience: str = "lifeos-client"
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 30

    token_encryption_key: SecretStr = SecretStr(_DEV_FALLBACK_TOKEN_KEK)
    token_encryption_key_version: str = "v1"  # noqa: S105

    cors_allowed_origins: list[str] = []
    auth_rate_limit_per_minute: int = 20

    # LLM provider configuration (OD-11: Groq initial, replaceable via BaseLLMProvider)
    llm_provider: str = "groq"
    llm_primary_model: str = "openai/gpt-oss-120b"
    llm_fast_model: str = "openai/gpt-oss-20b"
    groq_api_key: SecretStr | None = None
    llm_timeout_seconds: float = 20.0
    llm_temperature: float = 0.2

    # Notifications & lifecycle policies (OD-06, OD-08, OD-09)
    firebase_credentials_path: str | None = None
    agent_confirmation_ttl_minutes: int = 30
    data_retention_days: int = 90

    # External provider integrations (Phase 3: §4.2, SEC-05 — never ship in mobile app)
    google_client_id: str | None = None
    google_client_secret: SecretStr | None = None
    google_oauth_redirect_uri: str = "http://localhost:8000/api/v1/integrations/google/callback"
    google_maps_api_key: SecretStr | None = None
    google_webhook_channel_secret: SecretStr | None = None

    whatsapp_access_token: SecretStr | None = None
    whatsapp_phone_number_id: str | None = None
    whatsapp_verify_token: SecretStr | None = None
    whatsapp_app_secret: SecretStr | None = None

    external_http_timeout_seconds: float = 15.0

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        """Fail closed if insecure default secrets are used outside local dev/test."""
        if self.app_env in {"staging", "production"}:
            if self.jwt_secret_key.get_secret_value() == _DEV_FALLBACK_JWT_SECRET:
                raise ValueError("JWT_SECRET_KEY must be explicitly configured in staging/prod.")
            if self.token_encryption_key.get_secret_value() == _DEV_FALLBACK_TOKEN_KEK:
                raise ValueError(
                    "TOKEN_ENCRYPTION_KEY must be explicitly configured in staging/prod."
                )
        return self


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
