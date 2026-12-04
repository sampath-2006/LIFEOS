"""Calendar event references, appointment bookings, and WhatsApp identity links."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import JSONVariant, TenantScopedBase


def _utcnow() -> datetime:
    return datetime.now(UTC)


class CalendarEventRef(TenantScopedBase):
    """Reconciles external calendar events with explicit provenance & idempotency (§5.3, OD-07)."""

    __tablename__ = "calendar_event_refs"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "provider",
            "provider_calendar_id",
            "provider_event_id",
            name="uq_calendar_event_refs_provider_event",
        ),
    )

    provider: Mapped[str] = mapped_column(String(32), default="google", nullable=False)
    provider_calendar_id: Mapped[str] = mapped_column(
        String(256), default="primary", nullable=False
    )
    provider_event_id: Mapped[str] = mapped_column(String(256), nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    location: Mapped[str | None] = mapped_column(String(512), nullable=True)
    attendees: Mapped[list[str]] = mapped_column(JSONVariant, default=list, nullable=False)
    meeting_link: Mapped[str | None] = mapped_column(String(512), nullable=True)
    recurrence_rule: Mapped[str | None] = mapped_column(String(256), nullable=True)
    provenance: Mapped[str] = mapped_column(String(32), default="external_provider", nullable=False)
    etag: Mapped[str | None] = mapped_column(String(128), nullable=True)
    sync_state: Mapped[str] = mapped_column(String(32), default="synced", nullable=False)
    last_synced_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class Booking(TenantScopedBase):
    """Tracks appointment bookings and confirmed vs. uncertain outcomes (FR-PA-14, 15, 22)."""

    __tablename__ = "bookings"

    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    venue_name: Mapped[str] = mapped_column(String(256), nullable=False)
    venue_place_id: Mapped[str | None] = mapped_column(String(256), nullable=True)
    category: Mapped[str] = mapped_column(String(64), default="appointment", nullable=False)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    party_size: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    confirmation_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    provider_terms: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_extra: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant, default=dict, nullable=False
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class WhatsAppLink(TenantScopedBase):
    """Verified E.164 WhatsApp phone number mapped to a LIFEOS tenant (OD-03, SEC-03)."""

    __tablename__ = "whatsapp_links"

    wa_phone_number: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )
