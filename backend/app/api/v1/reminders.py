"""Reminders & notification device registration REST endpoints (FR-PA-09, FR-PA-18)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit_event
from app.core.auth import get_current_user
from app.core.authz import AuthorizationError
from app.core.database import get_db_session
from app.core.jobs import enqueue_reminder_job
from app.core.tasks_service import (
    cancel_reminder,
    create_reminder,
    list_reminders,
    register_device_token,
    update_reminder,
)
from app.models.schemas import (
    DeviceTokenRegisterRequest,
    DeviceTokenResponse,
    ReminderCreateRequest,
    ReminderResponse,
    ReminderStatus,
    ReminderUpdateRequest,
)
from app.models.user import User

router = APIRouter(tags=["reminders"])


@router.get("/reminders", response_model=list[ReminderResponse])
async def get_reminders(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    status_filter: Annotated[ReminderStatus | None, Query(alias="status")] = None,
) -> list[ReminderResponse]:
    """List reminders owned by the authenticated user."""
    items = await list_reminders(session, user_id=current_user.id, status_filter=status_filter)
    return [ReminderResponse.model_validate(item) for item in items]


@router.post("/reminders", response_model=ReminderResponse, status_code=status.HTTP_201_CREATED)
async def create_user_reminder(
    payload: ReminderCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ReminderResponse:
    """Create a reminder idempotently and schedule background delivery."""
    try:
        reminder = await create_reminder(session, user_id=current_user.id, payload=payload)
    except AuthorizationError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    await enqueue_reminder_job(reminder.id, current_user.id, reminder.scheduled_at)
    await record_audit_event(
        session,
        actor="user",
        action_type="reminder.create",
        result="success",
        user_id=current_user.id,
        resource_type="reminder",
        resource_id=str(reminder.id),
    )
    return ReminderResponse.model_validate(reminder)


@router.patch("/reminders/{reminder_id}", response_model=ReminderResponse)
async def patch_user_reminder(
    reminder_id: UUID,
    payload: ReminderUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ReminderResponse:
    """Update a user-owned reminder."""
    reminder = await update_reminder(
        session, user_id=current_user.id, reminder_id=reminder_id, payload=payload
    )
    if reminder is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found.")
    return ReminderResponse.model_validate(reminder)


@router.delete("/reminders/{reminder_id}", response_model=ReminderResponse)
async def cancel_user_reminder(
    reminder_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ReminderResponse:
    """Cancel a scheduled reminder owned by the authenticated user."""
    reminder = await cancel_reminder(session, user_id=current_user.id, reminder_id=reminder_id)
    if reminder is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found.")
    await record_audit_event(
        session,
        actor="user",
        action_type="reminder.cancel",
        result="success",
        user_id=current_user.id,
        resource_type="reminder",
        resource_id=str(reminder.id),
    )
    return ReminderResponse.model_validate(reminder)


@router.post(
    "/notifications/devices",
    response_model=DeviceTokenResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register_notification_device(
    payload: DeviceTokenRegisterRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> DeviceTokenResponse:
    """Register or update an Android FCM device token for the authenticated user."""
    device = await register_device_token(session, user_id=current_user.id, payload=payload)
    return DeviceTokenResponse.model_validate(device)
