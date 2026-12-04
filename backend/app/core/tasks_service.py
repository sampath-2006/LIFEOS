"""Shared tenant-scoped Tasks, Reminders, Device Tokens, and Quiet-Hours logic."""

from datetime import UTC, datetime, time, timedelta, tzinfo
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authz import AuthorizationError, fetch_user_owned
from app.models.schemas import (
    DeviceTokenRegisterRequest,
    ReminderCreateRequest,
    ReminderUpdateRequest,
    TaskCreateRequest,
    TaskUpdateRequest,
)
from app.models.task import DeviceToken, Reminder, Task
from app.models.user import User


def _parse_hhmm(raw: str | None) -> time | None:
    if not raw or ":" not in raw:
        return None
    parts = raw.strip().split(":", 1)
    try:
        return time(hour=int(parts[0]), minute=int(parts[1]))
    except (ValueError, TypeError):
        return None


def is_within_quiet_hours(
    user: User, now_utc: datetime | None = None
) -> tuple[bool, datetime | None]:
    """Return ``(in_quiet_hours, resume_at_utc)`` for the user's configured window (OD-08)."""
    start_t = _parse_hhmm(user.quiet_hours_start)
    end_t = _parse_hhmm(user.quiet_hours_end)
    if start_t is None or end_t is None or start_t == end_t:
        return False, None

    tz: tzinfo
    try:
        tz = ZoneInfo(user.timezone or "UTC")
    except ZoneInfoNotFoundError:
        tz = UTC

    utc_now = now_utc or datetime.now(UTC)
    local_now = utc_now.astimezone(tz)
    current_t = local_now.timetz().replace(tzinfo=None)

    if start_t < end_t:
        # Same-day window, e.g., 13:00 -> 15:00
        if start_t <= current_t < end_t:
            resume_local = datetime.combine(local_now.date(), end_t, tzinfo=tz)
            return True, resume_local.astimezone(UTC)
        return False, None

    # Overnight window, e.g., 22:00 -> 07:00
    if current_t >= start_t or current_t < end_t:
        resume_date = (
            local_now.date() if current_t < end_t else local_now.date() + timedelta(days=1)
        )
        resume_local = datetime.combine(resume_date, end_t, tzinfo=tz)
        return True, resume_local.astimezone(UTC)
    return False, None


async def create_task(
    session: AsyncSession,
    *,
    user_id: UUID,
    payload: TaskCreateRequest,
) -> Task:
    """Create a user-owned task or subtask (FR-PA-07, FR-PA-08)."""
    if payload.parent_task_id is not None:
        parent = await fetch_user_owned(
            session, Task, record_id=payload.parent_task_id, user_id=user_id
        )
        if parent is None:
            raise AuthorizationError("Parent task not found for this user.")

    task = Task(
        user_id=user_id,
        parent_task_id=payload.parent_task_id,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        due_at=payload.due_at,
        priority=payload.priority,
        status="todo",
        category=payload.category.strip() if payload.category else None,
        recurrence_rule=payload.recurrence_rule.strip() if payload.recurrence_rule else None,
    )
    session.add(task)
    await session.flush()
    return task


async def list_tasks(
    session: AsyncSession,
    *,
    user_id: UUID,
    status_filter: str | None = None,
) -> list[Task]:
    """List tasks strictly scoped to ``user_id`` ordered by due date then creation."""
    stmt = select(Task).where(Task.user_id == user_id)
    if status_filter:
        stmt = stmt.where(Task.status == status_filter)
    stmt = stmt.order_by(Task.created_at.desc())
    return list((await session.execute(stmt)).scalars().all())


async def update_task(
    session: AsyncSession,
    *,
    user_id: UUID,
    task_id: UUID,
    payload: TaskUpdateRequest,
) -> Task | None:
    """Update a user-owned task, managing ``completed_at`` transitions."""
    task = await fetch_user_owned(session, Task, record_id=task_id, user_id=user_id)
    if task is None:
        return None

    updates = payload.model_dump(exclude_unset=True)
    for field_name, value in updates.items():
        if isinstance(value, str) and field_name in {
            "title",
            "description",
            "category",
            "recurrence_rule",
        }:
            value = value.strip()
        setattr(task, field_name, value)

    if "status" in updates:
        if updates["status"] == "done":
            task.completed_at = datetime.now(UTC)
        elif updates["status"] in {"todo", "in_progress"}:
            task.completed_at = None

    await session.flush()
    return task


async def delete_task(
    session: AsyncSession,
    *,
    user_id: UUID,
    task_id: UUID,
) -> bool:
    """Delete a user-owned task if present."""
    task = await fetch_user_owned(session, Task, record_id=task_id, user_id=user_id)
    if task is None:
        return False
    await session.delete(task)
    await session.flush()
    return True


async def create_reminder(
    session: AsyncSession,
    *,
    user_id: UUID,
    payload: ReminderCreateRequest,
) -> Reminder:
    """Create a reminder idempotently using ``idempotency_key`` (FR-PA-09, NFR-03)."""
    idem_key = payload.idempotency_key or f"rem-{user_id}-{uuid4().hex}"
    existing_stmt = select(Reminder).where(
        Reminder.user_id == user_id,
        Reminder.idempotency_key == idem_key,
    )
    existing = (await session.execute(existing_stmt)).scalar_one_or_none()
    if existing is not None:
        return existing

    if payload.task_id is not None:
        task = await fetch_user_owned(session, Task, record_id=payload.task_id, user_id=user_id)
        if task is None:
            raise AuthorizationError("Referenced task not found for this user.")

    reminder = Reminder(
        user_id=user_id,
        task_id=payload.task_id,
        title=payload.title.strip(),
        scheduled_at=payload.scheduled_at,
        channel=payload.channel,
        is_urgent=payload.is_urgent,
        status="pending",
        idempotency_key=idem_key,
    )
    session.add(reminder)
    await session.flush()
    return reminder


async def list_reminders(
    session: AsyncSession,
    *,
    user_id: UUID,
    status_filter: str | None = None,
) -> list[Reminder]:
    """List reminders strictly scoped to ``user_id``."""
    stmt = select(Reminder).where(Reminder.user_id == user_id)
    if status_filter:
        stmt = stmt.where(Reminder.status == status_filter)
    stmt = stmt.order_by(Reminder.scheduled_at.asc())
    return list((await session.execute(stmt)).scalars().all())


async def update_reminder(
    session: AsyncSession,
    *,
    user_id: UUID,
    reminder_id: UUID,
    payload: ReminderUpdateRequest,
) -> Reminder | None:
    """Update a user-owned reminder."""
    reminder = await fetch_user_owned(session, Reminder, record_id=reminder_id, user_id=user_id)
    if reminder is None:
        return None
    updates = payload.model_dump(exclude_unset=True)
    for field_name, value in updates.items():
        if isinstance(value, str) and field_name == "title":
            value = value.strip()
        setattr(reminder, field_name, value)
    await session.flush()
    return reminder


async def cancel_reminder(
    session: AsyncSession,
    *,
    user_id: UUID,
    reminder_id: UUID,
) -> Reminder | None:
    """Cancel a user-owned reminder."""
    reminder = await fetch_user_owned(session, Reminder, record_id=reminder_id, user_id=user_id)
    if reminder is None:
        return None
    reminder.status = "cancelled"
    reminder.delivery_outcome = "cancelled_by_user"
    await session.flush()
    return reminder


async def register_device_token(
    session: AsyncSession,
    *,
    user_id: UUID,
    payload: DeviceTokenRegisterRequest,
) -> DeviceToken:
    """Register or reassign an active FCM device token for ``user_id``."""
    stmt = select(DeviceToken).where(DeviceToken.fcm_token == payload.fcm_token)
    existing = (await session.execute(stmt)).scalar_one_or_none()
    if existing is not None:
        existing.user_id = user_id
        existing.platform = payload.platform
        existing.device_name = payload.device_name
        existing.is_active = True
        await session.flush()
        return existing

    token = DeviceToken(
        user_id=user_id,
        fcm_token=payload.fcm_token,
        platform=payload.platform,
        device_name=payload.device_name,
        is_active=True,
    )
    session.add(token)
    await session.flush()
    return token
