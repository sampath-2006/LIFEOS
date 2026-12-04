"""Config-driven LLM provider factory and observability recorder (SDD §5.1, §6.3)."""

from typing import Literal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.telemetry import get_correlation_id
from app.llm.base import BaseLLMProvider, LLMProviderError
from app.llm.providers.groq_adapter import GroqAdapter
from app.models.audit import LLMTelemetry


def get_llm_provider(tier: Literal["primary", "fast"] = "primary") -> BaseLLMProvider:
    """Instantiate the configured LLM adapter without hardcoding model IDs in agent logic."""
    settings = get_settings()
    model_id = settings.llm_primary_model if tier == "primary" else settings.llm_fast_model
    provider_key = settings.llm_provider.strip().lower()

    if provider_key == "groq":
        api_key = settings.groq_api_key.get_secret_value() if settings.groq_api_key else None
        return GroqAdapter(
            api_key=api_key,
            model_id=model_id,
            timeout_seconds=settings.llm_timeout_seconds,
            default_temperature=settings.llm_temperature,
        )

    raise LLMProviderError(
        f"Unsupported or unapproved LLM provider: '{settings.llm_provider}'.",
        error_category="unconfigured",
    )


async def record_llm_telemetry(
    session: AsyncSession,
    *,
    user_id: UUID,
    provider: str,
    model_id: str,
    latency_ms: int,
    outcome: str,
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
    error_category: str | None = None,
) -> LLMTelemetry:
    """Persist model inference telemetry without storing raw prompts or PII (SRS §6.3)."""
    entry = LLMTelemetry(
        correlation_id=get_correlation_id(),
        user_id=user_id,
        provider=provider,
        model_id=model_id,
        latency_ms=latency_ms,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        outcome=outcome,
        error_category=error_category,
    )
    session.add(entry)
    await session.flush()
    return entry
