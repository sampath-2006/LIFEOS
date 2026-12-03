"""Redacted audit log persistence service (FR-PA-21, SEC-08)."""

from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.telemetry import get_correlation_id, redact_sensitive_data
from app.models.audit import AuditLog


async def record_audit_event(
    session: AsyncSession,
    *,
    actor: str,
    action_type: str,
    result: str,
    user_id: UUID | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    provider: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    """Persist an audit trail event after redacting any sensitive metadata."""
    sanitized_metadata = redact_sensitive_data(metadata or {})
    entry = AuditLog(
        correlation_id=get_correlation_id(),
        user_id=user_id,
        actor=actor,
        action_type=action_type,
        resource_type=resource_type,
        resource_id=resource_id,
        provider=provider,
        result=result,
        metadata_redacted=sanitized_metadata if isinstance(sanitized_metadata, dict) else {},
    )
    session.add(entry)
    await session.flush()
    return entry
