"""Phase 3 calendar refs, bookings, whatsapp links, and integration center metrics.

Revision ID: 0003_phase3_integrations_calendar_bookings
Revises: 0002_phase2_tasks_reminders_agent
Create Date: 2026-12-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_phase3_integrations_calendar_bookings"
down_revision: str | Sequence[str] | None = "0002_phase2_tasks_reminders_agent"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSON_VARIANT = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.add_column(
        "integration_connections",
        sa.Column("last_operation", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "integration_connections",
        sa.Column("last_http_method", sa.String(length=12), nullable=True),
    )
    op.add_column(
        "integration_connections",
        sa.Column("last_http_status", sa.Integer(), nullable=True),
    )
    op.add_column(
        "integration_connections",
        sa.Column("last_latency_ms", sa.Integer(), nullable=True),
    )
    op.add_column(
        "integration_connections",
        sa.Column("rate_limit_remaining", sa.Integer(), nullable=True),
    )

    op.create_table(
        "calendar_event_refs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("provider_calendar_id", sa.String(length=256), nullable=False),
        sa.Column("provider_event_id", sa.String(length=256), nullable=False),
        sa.Column("title", sa.String(length=256), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("location", sa.String(length=512), nullable=True),
        sa.Column("attendees", _JSON_VARIANT, nullable=False),
        sa.Column("meeting_link", sa.String(length=512), nullable=True),
        sa.Column("recurrence_rule", sa.String(length=256), nullable=True),
        sa.Column("provenance", sa.String(length=32), nullable=False),
        sa.Column("etag", sa.String(length=128), nullable=True),
        sa.Column("sync_state", sa.String(length=32), nullable=False),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_calendar_event_refs_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_calendar_event_refs")),
        sa.UniqueConstraint(
            "user_id",
            "provider",
            "provider_calendar_id",
            "provider_event_id",
            name="uq_calendar_event_refs_provider_event",
        ),
    )
    op.create_index(
        op.f("ix_calendar_event_refs_start_at"),
        "calendar_event_refs",
        ["start_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_calendar_event_refs_user_id"),
        "calendar_event_refs",
        ["user_id"],
        unique=False,
    )

    op.create_table(
        "bookings",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("venue_name", sa.String(length=256), nullable=False),
        sa.Column("venue_place_id", sa.String(length=256), nullable=True),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("party_size", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("confirmation_ref", sa.String(length=128), nullable=True),
        sa.Column("provider_terms", sa.Text(), nullable=True),
        sa.Column("metadata_extra", _JSON_VARIANT, nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_bookings_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bookings")),
        sa.UniqueConstraint("idempotency_key", name=op.f("uq_bookings_idempotency_key")),
    )
    op.create_index(op.f("ix_bookings_status"), "bookings", ["status"], unique=False)
    op.create_index(op.f("ix_bookings_user_id"), "bookings", ["user_id"], unique=False)

    op.create_table(
        "whatsapp_links",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("wa_phone_number", sa.String(length=32), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=True),
        sa.Column("is_verified", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_whatsapp_links_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_whatsapp_links")),
        sa.UniqueConstraint("wa_phone_number", name=op.f("uq_whatsapp_links_wa_phone_number")),
    )
    op.create_index(op.f("ix_whatsapp_links_user_id"), "whatsapp_links", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_whatsapp_links_user_id"), table_name="whatsapp_links")
    op.drop_table("whatsapp_links")

    op.drop_index(op.f("ix_bookings_user_id"), table_name="bookings")
    op.drop_index(op.f("ix_bookings_status"), table_name="bookings")
    op.drop_table("bookings")

    op.drop_index(op.f("ix_calendar_event_refs_user_id"), table_name="calendar_event_refs")
    op.drop_index(op.f("ix_calendar_event_refs_start_at"), table_name="calendar_event_refs")
    op.drop_table("calendar_event_refs")

    op.drop_column("integration_connections", "rate_limit_remaining")
    op.drop_column("integration_connections", "last_latency_ms")
    op.drop_column("integration_connections", "last_http_status")
    op.drop_column("integration_connections", "last_http_method")
    op.drop_column("integration_connections", "last_operation")
