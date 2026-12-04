"""External provider integration and encrypted token store model (SDD §4, SEC-05)."""

from datetime import UTC, datetime

from sqlalchemy import DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import JSONVariant, TenantScopedBase


def _utcnow() -> datetime:
    return datetime.now(UTC)


class IntegrationConnection(TenantScopedBase):
    """User-scoped external provider connection with envelope-encrypted credentials."""

    __tablename__ = "integration_connections"
    __table_args__ = (
        UniqueConstraint("user_id", "provider", name="uq_integration_connections_user_provider"),
    )

    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    encrypted_tokens: Mapped[str] = mapped_column(Text, nullable=False)
    key_version: Mapped[str] = mapped_column(String(16), default="v1", nullable=False)
    granted_scopes: Mapped[list[str]] = mapped_column(JSONVariant, default=list, nullable=False)
    selected_calendars: Mapped[list[str]] = mapped_column(JSONVariant, default=list, nullable=False)
    sync_cursor: Mapped[str | None] = mapped_column(Text, nullable=True)
    watch_channel_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    watch_resource_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    watch_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    health_status: Mapped[str] = mapped_column(String(32), default="connected", nullable=False)
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_operation: Mapped[str | None] = mapped_column(String(128), nullable=True)
    last_http_method: Mapped[str | None] = mapped_column(String(12), nullable=True)
    last_http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rate_limit_remaining: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )
