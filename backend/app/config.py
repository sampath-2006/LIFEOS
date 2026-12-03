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
    app_version: str = "0.1.0"
    app_env: Literal["development", "test", "staging", "production"] = "development"

    database_url: str = "postgresql+asyncpg://lifeos:lifeos_dev_password@localhost:5432/lifeos"
    database_echo: bool = False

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

    llm_provider: str = "groq"
    llm_primary_model: str = "openai/gpt-oss-120b"
    llm_fast_model: str = "openai/gpt-oss-20b"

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
