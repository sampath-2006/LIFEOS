"""Google Calendar API adapter with multi-calendar support & conflict checks (FR-PA-03..06)."""

import time
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote
from uuid import UUID, uuid4

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.integrations.base import (
    CalendarConflict,
    CalendarEventData,
    CalendarSummary,
    ProviderIntegrationError,
)
from app.integrations.google_oauth import get_valid_google_access_token
from app.integrations.registry import IntegrationRegistry
from app.models.calendar_booking import CalendarEventRef
from app.models.integration import IntegrationConnection

GOOGLE_CALENDAR_BASE = "https://www.googleapis.com/calendar/v3"


def _parse_google_dt(raw: dict[str, Any]) -> tuple[datetime, str]:
    if "dateTime" in raw:
        dt = datetime.fromisoformat(str(raw["dateTime"]).replace("Z", "+00:00"))
        return dt.astimezone(UTC), str(raw.get("timeZone") or "UTC")
    # All-day date format YYYY-MM-DD
    dt = datetime.fromisoformat(f"{raw['date']}T00:00:00+00:00")
    return dt, "UTC"


def _to_event_data(calendar_id: str, item: dict[str, Any]) -> CalendarEventData:
    start_at, tz = _parse_google_dt(item.get("start", {"dateTime": datetime.now(UTC).isoformat()}))
    end_at, _ = _parse_google_dt(item.get("end", {"dateTime": start_at.isoformat()}))
    attendees = [
        str(att.get("email"))
        for att in item.get("attendees", [])
        if isinstance(att, dict) and att.get("email")
    ]
    recurrence = item.get("recurrence")
    return CalendarEventData(
        provider_calendar_id=calendar_id,
        provider_event_id=str(item["id"]),
        title=str(item.get("summary") or "(No title)"),
        description=item.get("description"),
        start_at=start_at,
        end_at=end_at,
        timezone=tz,
        location=item.get("location"),
        attendees=attendees,
        meeting_link=item.get("hangoutLink"),
        recurrence_rule=recurrence[0] if isinstance(recurrence, list) and recurrence else None,
        etag=item.get("etag"),
    )


def detect_calendar_conflicts(
    events: list[CalendarEventData],
    *,
    start_at: datetime,
    end_at: datetime,
    exclude_event_id: str | None = None,
) -> list[CalendarConflict]:
    """Detect overlapping events across user-selected calendars (FR-PA-05)."""
    target_start = start_at.astimezone(UTC)
    target_end = end_at.astimezone(UTC)
    conflicts: list[CalendarConflict] = []
    for ev in events:
        if exclude_event_id and ev.provider_event_id == exclude_event_id:
            continue
        ev_start = ev.start_at.astimezone(UTC)
        ev_end = ev.end_at.astimezone(UTC)
        if ev_start < target_end and ev_end > target_start:
            conflicts.append(
                CalendarConflict(
                    conflicting_event_id=ev.provider_event_id,
                    calendar_id=ev.provider_calendar_id,
                    title=ev.title,
                    start_at=ev_start,
                    end_at=ev_end,
                )
            )
    return conflicts


class GoogleCalendarAdapter:
    """Async Google Calendar API v3 adapter scoped to an authenticated user."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        user_id: UUID,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._session = session
        self._user_id = user_id
        self._http_client = http_client

    async def _request(
        self,
        method: str,
        path: str,
        *,
        operation: str,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        token = await get_valid_google_access_token(
            self._session, user_id=self._user_id, http_client=self._http_client
        )
        headers = {"Authorization": f"Bearer {token}"}
        url = f"{GOOGLE_CALENDAR_BASE}{path}"
        started = time.perf_counter()

        async def _send(client: httpx.AsyncClient) -> httpx.Response:
            return await client.request(method, url, headers=headers, params=params, json=json_body)

        try:
            if self._http_client is not None:
                resp = await _send(self._http_client)
            else:
                timeout = get_settings().external_http_timeout_seconds
                async with httpx.AsyncClient(timeout=timeout) as client:
                    resp = await _send(client)
        except httpx.HTTPError as exc:
            latency_ms = max(1, int((time.perf_counter() - started) * 1000))
            await IntegrationRegistry.record_operation(
                self._session,
                user_id=self._user_id,
                provider="google",
                operation=operation,
                http_method=method,
                http_status=None,
                latency_ms=latency_ms,
                success=False,
                error_message=type(exc).__name__,
            )
            raise ProviderIntegrationError(
                "Google Calendar network error.",
                error_category="provider_unavailable",
            ) from exc

        latency_ms = max(1, int((time.perf_counter() - started) * 1000))
        if resp.status_code in {401, 403}:
            await IntegrationRegistry.record_operation(
                self._session,
                user_id=self._user_id,
                provider="google",
                operation=operation,
                http_method=method,
                http_status=resp.status_code,
                latency_ms=latency_ms,
                success=False,
                error_message="authorization_failed",
                health_status="reconnect_required",
            )
            raise ProviderIntegrationError(
                "Google Calendar permission expired or was revoked. Please reconnect.",
                error_category="auth_revoked",
                status_code=resp.status_code,
            )

        if resp.status_code == 429 or resp.status_code >= 500:
            await IntegrationRegistry.record_operation(
                self._session,
                user_id=self._user_id,
                provider="google",
                operation=operation,
                http_method=method,
                http_status=resp.status_code,
                latency_ms=latency_ms,
                success=False,
                error_message=f"http_{resp.status_code}",
            )
            raise ProviderIntegrationError(
                "Google Calendar is temporarily unavailable or rate-limited.",
                error_category="rate_limit" if resp.status_code == 429 else "provider_unavailable",
                status_code=resp.status_code,
            )

        if resp.status_code >= 400:
            await IntegrationRegistry.record_operation(
                self._session,
                user_id=self._user_id,
                provider="google",
                operation=operation,
                http_method=method,
                http_status=resp.status_code,
                latency_ms=latency_ms,
                success=False,
                error_message=f"http_{resp.status_code}",
            )
            raise ProviderIntegrationError(
                f"Google Calendar rejected request (HTTP {resp.status_code}).",
                error_category="invalid_request",
                status_code=resp.status_code,
            )

        await IntegrationRegistry.record_operation(
            self._session,
            user_id=self._user_id,
            provider="google",
            operation=operation,
            http_method=method,
            http_status=resp.status_code,
            latency_ms=latency_ms,
            success=True,
        )
        return dict(resp.json()) if resp.content else {}

    async def list_calendars(self) -> list[CalendarSummary]:
        """List all Google calendars accessible under the user's connected account (OD-07)."""
        data = await self._request(
            "GET", "/users/me/calendarList", operation="calendar.calendarList.list"
        )
        return [
            CalendarSummary(
                calendar_id=str(item["id"]),
                summary=str(item.get("summary") or item["id"]),
                primary=bool(item.get("primary", False)),
            )
            for item in data.get("items", [])
        ]

    async def list_events(
        self,
        *,
        calendar_id: str,
        time_min: datetime,
        time_max: datetime,
    ) -> list[CalendarEventData]:
        """Fetch events in a time window for a specific calendar and reconcile local refs."""
        encoded_cal = quote(calendar_id, safe="")
        data = await self._request(
            "GET",
            f"/calendars/{encoded_cal}/events",
            operation="calendar.events.list",
            params={
                "timeMin": time_min.astimezone(UTC).isoformat(),
                "timeMax": time_max.astimezone(UTC).isoformat(),
                "singleEvents": "true",
                "orderBy": "startTime",
                "maxResults": 50,
            },
        )
        events = [_to_event_data(calendar_id, item) for item in data.get("items", [])]
        await self._reconcile_event_refs(events, provenance="external_provider")
        return events

    async def list_events_across_selected_calendars(
        self, *, time_min: datetime, time_max: datetime
    ) -> list[CalendarEventData]:
        """Read events across all user-selected Google calendars (OD-07)."""
        conn_stmt = select(IntegrationConnection).where(
            IntegrationConnection.user_id == self._user_id,
            IntegrationConnection.provider == "google",
        )
        conn = (await self._session.execute(conn_stmt)).scalar_one_or_none()
        calendar_ids = (
            list(conn.selected_calendars)
            if conn is not None and conn.selected_calendars
            else ["primary"]
        )
        all_events: list[CalendarEventData] = []
        for cal_id in calendar_ids:
            all_events.extend(
                await self.list_events(calendar_id=cal_id, time_min=time_min, time_max=time_max)
            )
        all_events.sort(key=lambda ev: ev.start_at)
        return all_events

    async def create_event(
        self,
        *,
        calendar_id: str,
        title: str,
        start_at: datetime,
        end_at: datetime,
        timezone: str = "UTC",
        description: str | None = None,
        attendees: list[str] | None = None,
    ) -> CalendarEventData:
        """Insert a calendar event and persist its provider reference (§5.3)."""
        encoded_cal = quote(calendar_id, safe="")
        body: dict[str, Any] = {
            "summary": title,
            "start": {"dateTime": start_at.astimezone(UTC).isoformat(), "timeZone": timezone},
            "end": {"dateTime": end_at.astimezone(UTC).isoformat(), "timeZone": timezone},
        }
        if description:
            body["description"] = description
        if attendees:
            body["attendees"] = [{"email": email} for email in attendees]

        created = await self._request(
            "POST",
            f"/calendars/{encoded_cal}/events",
            operation="calendar.events.insert",
            json_body=body,
        )
        event_data = _to_event_data(calendar_id, created)
        await self._reconcile_event_refs([event_data], provenance="agent_inference")
        return event_data

    async def update_event(
        self,
        *,
        calendar_id: str,
        event_id: str,
        title: str | None = None,
        start_at: datetime | None = None,
        end_at: datetime | None = None,
    ) -> CalendarEventData:
        """Patch an existing calendar event (requires confirmation gate per OD-06)."""
        encoded_cal = quote(calendar_id, safe="")
        encoded_ev = quote(event_id, safe="")
        body: dict[str, Any] = {}
        if title is not None:
            body["summary"] = title
        if start_at is not None:
            body["start"] = {"dateTime": start_at.astimezone(UTC).isoformat()}
        if end_at is not None:
            body["end"] = {"dateTime": end_at.astimezone(UTC).isoformat()}

        updated = await self._request(
            "PATCH",
            f"/calendars/{encoded_cal}/events/{encoded_ev}",
            operation="calendar.events.update",
            json_body=body,
        )
        event_data = _to_event_data(calendar_id, updated)
        await self._reconcile_event_refs([event_data], provenance="agent_inference")
        return event_data

    async def delete_event(self, *, calendar_id: str, event_id: str) -> None:
        """Delete a calendar event and update local sync state (requires confirmation per OD-06)."""
        encoded_cal = quote(calendar_id, safe="")
        encoded_ev = quote(event_id, safe="")
        await self._request(
            "DELETE",
            f"/calendars/{encoded_cal}/events/{encoded_ev}",
            operation="calendar.events.delete",
        )
        stmt = select(CalendarEventRef).where(
            CalendarEventRef.user_id == self._user_id,
            CalendarEventRef.provider == "google",
            CalendarEventRef.provider_calendar_id == calendar_id,
            CalendarEventRef.provider_event_id == event_id,
        )
        ref = (await self._session.execute(stmt)).scalar_one_or_none()
        if ref is not None:
            ref.sync_state = "deleted"
            await self._session.flush()

    async def register_watch(self, *, calendar_id: str, webhook_url: str) -> str:
        """Register a Google Calendar push watch channel and store expiry metadata."""
        encoded_cal = quote(calendar_id, safe="")
        channel_id = f"lifeos-cal-{uuid4().hex}"
        webhook_secret = get_settings().google_webhook_channel_secret
        channel_token = webhook_secret.get_secret_value() if webhook_secret else ""
        resp = await self._request(
            "POST",
            f"/calendars/{encoded_cal}/events/watch",
            operation="calendar.events.watch",
            json_body={
                "id": channel_id,
                "type": "web_hook",
                "address": webhook_url,
                "token": channel_token,
            },
        )
        stmt = select(IntegrationConnection).where(
            IntegrationConnection.user_id == self._user_id,
            IntegrationConnection.provider == "google",
        )
        conn = (await self._session.execute(stmt)).scalar_one_or_none()
        if conn is not None:
            conn.watch_channel_id = channel_id
            conn.watch_resource_id = resp.get("resourceId")
            if resp.get("expiration"):
                conn.watch_expires_at = datetime.fromtimestamp(
                    int(resp["expiration"]) / 1000.0, tz=UTC
                )
            await self._session.flush()
        return channel_id

    async def _reconcile_event_refs(
        self, events: list[CalendarEventData], *, provenance: str
    ) -> None:
        now = datetime.now(UTC)
        for ev in events:
            stmt = select(CalendarEventRef).where(
                CalendarEventRef.user_id == self._user_id,
                CalendarEventRef.provider == "google",
                CalendarEventRef.provider_calendar_id == ev.provider_calendar_id,
                CalendarEventRef.provider_event_id == ev.provider_event_id,
            )
            existing = (await self._session.execute(stmt)).scalar_one_or_none()
            if existing is not None:
                existing.title = ev.title
                existing.description = ev.description
                existing.start_at = ev.start_at
                existing.end_at = ev.end_at
                existing.timezone = ev.timezone
                existing.location = ev.location
                existing.attendees = ev.attendees
                existing.meeting_link = ev.meeting_link
                existing.recurrence_rule = ev.recurrence_rule
                existing.etag = ev.etag
                existing.sync_state = "synced"
                existing.last_synced_at = now
            else:
                self._session.add(
                    CalendarEventRef(
                        user_id=self._user_id,
                        provider="google",
                        provider_calendar_id=ev.provider_calendar_id,
                        provider_event_id=ev.provider_event_id,
                        title=ev.title,
                        description=ev.description,
                        start_at=ev.start_at,
                        end_at=ev.end_at,
                        timezone=ev.timezone,
                        location=ev.location,
                        attendees=ev.attendees,
                        meeting_link=ev.meeting_link,
                        recurrence_rule=ev.recurrence_rule,
                        provenance=provenance,
                        etag=ev.etag,
                        sync_state="synced",
                        last_synced_at=now,
                    )
                )
        await self._session.flush()
