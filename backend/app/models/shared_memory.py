"""Permission-gated cross-agent shared memory model (SDD §4, FR-PA-19)."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import JSONVariant, TenantScopedBase


def _utcnow() -> datetime:
    return datetime.now(UTC)


class SharedMemoryItem(TenantScopedBase):
    """User-scoped shared memory record governed by category & allowed_agents."""

    __tablename__ = "shared_memory_items"

    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    content: Mapped[dict[str, Any]] = mapped_column(JSONVariant, nullable=False)
    provenance: Mapped[str] = mapped_column(String(32), nullable=False)
    allowed_agents: Mapped[list[str]] = mapped_column(JSONVariant, default=list, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )
