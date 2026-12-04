"""Calendar read, live sync, and multi-calendar selection routes (FR-PA-03, OD-07)."""

from datetime import UTC, datetime, timedelta
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.agents import get_external_http_client
from app.core.auth import get_current_user
from app.core.authz import AuthorizationError
from app.core.database import get_db_session
from app.integrations.base import ProviderIntegrationError
from app.integrations.google_calendar import GoogleCalendarAdapter
from app.models.calendar_booking import CalendarEventRef
from app.models.integration import IntegrationConnection
from app.models.schemas import (
    CalendarEventResponse,
    CalendarInfoResponse,
    SelectedCalendarsUpdateRequest,
)
from app.models.user import User

router = APIRouter(prefix="/calendar", tags=["calendar"])


@router.get("/events", response_model=list[CalendarEventResponse])
async def get_calendar_events(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    http_client: Annotated[httpx.AsyncClient | None, Depends(get_external_http_client)],
    sync: Annotated[bool, Query()] = False,
) -> list[CalendarEventResponse]:
    """Return user-scoped synced calendar events (optionally triggering live sync)."""
    if sync:
        now = datetime.now(UTC)
        adapter = GoogleCalendarAdapter(session, user_id=current_user.id, http_client=http_client)
        try:
            await adapter.list_events_across_selected_calendars(
                time_min=now - timedelta(days=1),
                time_max=now + timedelta(days=30),
            )
        except (ProviderIntegrationError, AuthorizationError) as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
            ) from exc

    stmt = (
        select(CalendarEventRef)
        .where(
            CalendarEventRef.user_id == current_user.id,
            CalendarEventRef.sync_state != "deleted",
        )
        .order_by(CalendarEventRef.start_at.asc())
    )
    rows = list((await session.execute(stmt)).scalars().all())
    return [CalendarEventResponse.model_validate(row) for row in rows]


@router.get("/calendars", response_model=list[CalendarInfoResponse])
async def list_available_calendars(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    http_client: Annotated[httpx.AsyncClient | None, Depends(get_external_http_client)],
) -> list[CalendarInfoResponse]:
    """List Google calendars available under the user's connected account (OD-07)."""
    conn_stmt = select(IntegrationConnection).where(
        IntegrationConnection.user_id == current_user.id,
        IntegrationConnection.provider == "google",
    )
    conn = (await session.execute(conn_stmt)).scalar_one_or_none()
    selected_set = set(conn.selected_calendars) if conn is not None else {"primary"}

    adapter = GoogleCalendarAdapter(session, user_id=current_user.id, http_client=http_client)
    try:
        cals = await adapter.list_calendars()
    except (ProviderIntegrationError, AuthorizationError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc

    return [
        CalendarInfoResponse(
            calendar_id=c.calendar_id,
            summary=c.summary,
            primary=c.primary,
            selected=c.calendar_id in selected_set,
        )
        for c in cals
    ]


@router.patch("/calendars", response_model=list[str])
async def update_selected_calendars(
    payload: SelectedCalendarsUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[str]:
    """Select which Google calendars are included in reads and conflict detection (OD-07)."""
    stmt = select(IntegrationConnection).where(
        IntegrationConnection.user_id == current_user.id,
        IntegrationConnection.provider == "google",
    )
    conn = (await session.execute(stmt)).scalar_one_or_none()
    if conn is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connect your Google account before selecting calendars.",
        )
    conn.selected_calendars = list(dict.fromkeys(payload.calendar_ids))
    await session.flush()
    return list(conn.selected_calendars)
