"""Integration health, sync cursor, and API Integration Center status registry (SDD §4.3)."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.telemetry import redact_sensitive_data
from app.models.integration import IntegrationConnection
from app.models.schemas import IntegrationStatusItem, IntegrationStatusResponse

PROVIDER_SUPPORTED_OPERATIONS: dict[str, list[str]] = {
    "google": [
        "calendar.events.list",
        "calendar.events.insert",
        "calendar.events.update",
        "calendar.events.delete",
        "calendar.events.watch",
        "gmail.messages.list",
        "gmail.messages.get",
        "gmail.drafts.create",
        "gmail.messages.send",
        "gmail.users.watch",
    ],
    "google_maps": ["places.searchText", "places.details"],
    "sandbox_booking": [
        "booking.availability.check",
        "booking.create",
        "booking.cancel",
    ],
    "whatsapp": ["whatsapp.messages.send", "whatsapp.webhooks.receive"],
    "fcm": ["fcm.messages.send", "fcm.devices.register"],
}


class IntegrationRegistry:
    """Tracks integration health, telemetry, and safe status projections."""

    @staticmethod
    async def record_operation(
        session: AsyncSession,
        *,
        user_id: UUID,
        provider: str,
        operation: str,
        http_method: str,
        http_status: int | None,
        latency_ms: int,
        success: bool,
        error_message: str | None = None,
        rate_limit_remaining: int | None = None,
        health_status: str | None = None,
    ) -> None:
        """Update operational telemetry on ``IntegrationConnection`` without leaking secrets."""
        stmt = select(IntegrationConnection).where(
            IntegrationConnection.user_id == user_id,
            IntegrationConnection.provider == provider,
        )
        conn = (await session.execute(stmt)).scalar_one_or_none()
        if conn is None:
            return

        now = datetime.now(UTC)
        conn.last_operation = operation
        conn.last_http_method = http_method
        conn.last_http_status = http_status
        conn.last_latency_ms = latency_ms
        if rate_limit_remaining is not None:
            conn.rate_limit_remaining = rate_limit_remaining

        if success:
            conn.last_sync_at = now
            conn.last_error = None
            conn.health_status = health_status or "connected"
        else:
            sanitized = redact_sensitive_data(error_message or "provider_error")
            conn.last_error = str(sanitized)[:500]
            conn.health_status = health_status or "degraded"

        await session.flush()

    @staticmethod
    async def get_status_for_user(
        session: AsyncSession, *, user_id: UUID
    ) -> IntegrationStatusResponse:
        """Build safe API Integration Center response (never exposes tokens or auth headers)."""
        settings = get_settings()
        stmt = select(IntegrationConnection).where(IntegrationConnection.user_id == user_id)
        rows = {row.provider: row for row in (await session.execute(stmt)).scalars().all()}

        items: list[IntegrationStatusItem] = []
        for provider, ops in PROVIDER_SUPPORTED_OPERATIONS.items():
            conn = rows.get(provider)
            if conn is not None:
                items.append(
                    IntegrationStatusItem(
                        provider=provider,
                        health_status=conn.health_status,
                        granted_scopes=list(conn.granted_scopes),
                        selected_calendars=list(conn.selected_calendars),
                        supported_operations=ops,
                        last_sync_at=conn.last_sync_at,
                        last_error=conn.last_error,
                        last_operation=conn.last_operation,
                        last_http_method=conn.last_http_method,
                        last_http_status=conn.last_http_status,
                        last_latency_ms=conn.last_latency_ms,
                        rate_limit_remaining=conn.rate_limit_remaining,
                        watch_expires_at=conn.watch_expires_at,
                    )
                )
            else:
                platform_status = _platform_provider_status(provider, settings)
                items.append(
                    IntegrationStatusItem(
                        provider=provider,
                        health_status=platform_status,
                        granted_scopes=[],
                        selected_calendars=[],
                        supported_operations=ops,
                        last_sync_at=None,
                        last_error=None,
                    )
                )
        return IntegrationStatusResponse(integrations=items)


def _platform_provider_status(provider: str, settings: object) -> str:
    if provider == "sandbox_booking":
        return "available"
    if provider == "google_maps":
        return "configured" if getattr(settings, "google_maps_api_key", None) else "unconfigured"
    if provider == "whatsapp":
        return (
            "configured"
            if getattr(settings, "whatsapp_access_token", None)
            and getattr(settings, "whatsapp_phone_number_id", None)
            else "unconfigured"
        )
    if provider == "fcm":
        return (
            "configured" if getattr(settings, "firebase_credentials_path", None) else "unconfigured"
        )
    return "disconnected"
