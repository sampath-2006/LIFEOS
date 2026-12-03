"""External provider integration and encrypted token store model (SDD §4, SEC-05)."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, JSONVariant


def _utcnow() -> datetime:
    return datetime.now(UTC)


class IntegrationConnection(Base):
    """User-scoped external provider connection with envelope-encrypted credentials."""

    __tablename__ = "integration_connections"
    __table_args__ = (
        UniqueConstraint("user_id", "provider", name="uq_integration_connections_user_provider"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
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
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )
