"""Server-side tenant isolation, agent lifecycle, and credential vault guards (SEC-02..05)."""

from typing import Protocol
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped

from app.config import get_settings
from app.core.security import TokenVault
from app.models.integration import IntegrationConnection
from app.models.user import AgentState


class UserOwnedModel(Protocol):
    """Protocol for ORM models carrying a non-null tenant ``user_id`` column."""

    id: Mapped[UUID]
    user_id: Mapped[UUID]


class AuthorizationError(Exception):
    """Raised when a resource access or agent lifecycle check fails."""


class AgentDisabledError(AuthorizationError):
    """Raised when an operation is attempted for a disabled agent (FR-PA-20)."""


def get_token_vault() -> TokenVault:
    """Instantiate the TokenVault from environment-configured KEK."""
    settings = get_settings()
    return TokenVault(
        kek_b64=settings.token_encryption_key.get_secret_value(),
        key_version=settings.token_encryption_key_version,
    )


async def fetch_user_owned[ModelT: UserOwnedModel](
    session: AsyncSession,
    model: type[ModelT],
    *,
    record_id: UUID,
    user_id: UUID,
) -> ModelT | None:
    """Fetch a single record strictly scoped to ``user_id`` (SEC-03)."""
    stmt = select(model).where(model.id == record_id, model.user_id == user_id)
    return (await session.execute(stmt)).scalar_one_or_none()


async def list_user_owned[ModelT: UserOwnedModel](
    session: AsyncSession,
    model: type[ModelT],
    *,
    user_id: UUID,
) -> list[ModelT]:
    """List all records of ``model`` strictly scoped to ``user_id`` (SEC-03)."""
    stmt = select(model).where(model.user_id == user_id)
    return list((await session.execute(stmt)).scalars().all())


async def require_agent_enabled(
    session: AsyncSession,
    *,
    user_id: UUID,
    agent_key: str,
) -> AgentState:
    """Verify that the target agent exists and is enabled for ``user_id`` (FR-PA-20)."""
    stmt = select(AgentState).where(
        AgentState.user_id == user_id,
        AgentState.agent_key == agent_key,
    )
    state = (await session.execute(stmt)).scalar_one_or_none()
    if state is None or not state.is_enabled:
        raise AgentDisabledError(f"Agent '{agent_key}' is disabled for this user.")
    return state


async def store_integration_tokens(
    session: AsyncSession,
    *,
    user_id: UUID,
    provider: str,
    raw_token_payload: str,
    granted_scopes: list[str],
    selected_calendars: list[str] | None = None,
) -> IntegrationConnection:
    """Encrypt and store provider credentials scoped strictly to ``user_id`` (SEC-05)."""
    vault = get_token_vault()
    settings = get_settings()
    encrypted = vault.encrypt(raw_token_payload, user_id=user_id, provider=provider)

    stmt = select(IntegrationConnection).where(
        IntegrationConnection.user_id == user_id,
        IntegrationConnection.provider == provider,
    )
    existing = (await session.execute(stmt)).scalar_one_or_none()
    if existing is not None:
        existing.encrypted_tokens = encrypted
        existing.key_version = settings.token_encryption_key_version
        existing.granted_scopes = granted_scopes
        if selected_calendars is not None:
            existing.selected_calendars = selected_calendars
        existing.health_status = "connected"
        existing.last_error = None
        await session.flush()
        return existing

    connection = IntegrationConnection(
        user_id=user_id,
        provider=provider,
        encrypted_tokens=encrypted,
        key_version=settings.token_encryption_key_version,
        granted_scopes=granted_scopes,
        selected_calendars=selected_calendars or [],
        health_status="connected",
    )
    session.add(connection)
    await session.flush()
    return connection


async def load_integration_tokens(
    session: AsyncSession,
    *,
    user_id: UUID,
    provider: str,
) -> str:
    """Load and decrypt provider tokens strictly for ``user_id`` and ``provider``."""
    stmt = select(IntegrationConnection).where(
        IntegrationConnection.user_id == user_id,
        IntegrationConnection.provider == provider,
    )
    connection = (await session.execute(stmt)).scalar_one_or_none()
    if connection is None:
        raise AuthorizationError(f"No '{provider}' integration found for user.")

    vault = get_token_vault()
    return vault.decrypt(
        connection.encrypted_tokens,
        user_id=user_id,
        provider=provider,
    )
