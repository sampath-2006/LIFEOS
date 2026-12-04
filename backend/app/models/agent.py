"""Conversational thread history and pending confirmation models (SEC-07, OD-09)."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Boolean, DateTime, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import JSONVariant, TenantScopedBase


def _utcnow() -> datetime:
    return datetime.now(UTC)


class ChatMessage(TenantScopedBase):
    """Persisted conversational turn scoped strictly to ``user_id`` (90-day retention)."""

    __tablename__ = "chat_messages"

    thread_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    clarification_needed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    confirmation_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False, index=True
    )


class PendingConfirmation(TenantScopedBase):
    """Explicit user confirmation request for consequential actions (SEC-07)."""

    __tablename__ = "pending_confirmations"

    thread_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_summary: Mapped[dict[str, Any]] = mapped_column(JSONVariant, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
