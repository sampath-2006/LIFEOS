"""Allowlisted backend tool wrappers for Agent 1 (strictly user_id-scoped)."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.jobs import enqueue_reminder_job
from app.core.memory import SharedMemoryService
from app.core.tasks_service import (
    cancel_reminder,
    create_reminder,
    create_task,
    delete_task,
    list_reminders,
    list_tasks,
    update_task,
)
from app.models.schemas import ReminderCreateRequest, TaskCreateRequest, TaskUpdateRequest


def _parse_optional_dt(raw: str | None) -> datetime | None:
    if not raw:
        return None
    normalized = raw.strip().replace("Z", "+00:00")
    return datetime.fromisoformat(normalized)


async def _find_task_by_id_or_title(
    session: AsyncSession,
    *,
    user_id: UUID,
    task_id: str | None,
    title: str | None,
) -> tuple[UUID | None, str | None]:
    if task_id:
        try:
            return UUID(task_id), None
        except ValueError:
            return None, "Invalid task identifier format."
    if not title:
        return None, "Task title or ID is required."
    tasks = await list_tasks(session, user_id=user_id)
    matches = [t for t in tasks if title.strip().lower() in t.title.lower()]
    if not matches:
        return None, f"No task matching '{title}' was found."
    if len(matches) > 1:
        names = ", ".join(t.title for t in matches[:3])
        return None, f"Multiple tasks match '{title}' ({names}). Please specify which one."
    return matches[0].id, None


async def execute_allowlisted_tool(
    session: AsyncSession,
    *,
    user_id: UUID,
    intent: str,
    entities: dict[str, Any],
    idempotency_seed: str,
) -> tuple[str, list[str]]:
    """Execute a Phase 2 allowlisted tool scoped strictly to ``user_id``."""
    if intent == "create_task":
        try:
            due_at = _parse_optional_dt(entities.get("due_at_iso"))
        except ValueError:
            return "The due date format was unclear. Please provide an ISO date/time.", []
        task = await create_task(
            session,
            user_id=user_id,
            payload=TaskCreateRequest(
                title=str(entities["title"]),
                description=entities.get("description"),
                due_at=due_at,
                priority=entities.get("priority") or "medium",
                category=entities.get("category"),
            ),
        )
        return f"Created task '{task.title}' (priority: {task.priority}).", ["create_task"]

    if intent == "list_tasks":
        tasks = await list_tasks(session, user_id=user_id)
        if not tasks:
            return "You have no tasks right now.", ["list_tasks"]
        lines = [f"- [{t.status}] {t.title} ({t.priority})" for t in tasks[:10]]
        return "Here are your tasks:\n" + "\n".join(lines), ["list_tasks"]

    if intent == "complete_task":
        target_id, err = await _find_task_by_id_or_title(
            session,
            user_id=user_id,
            task_id=entities.get("task_id"),
            title=entities.get("title"),
        )
        if err or target_id is None:
            return err or "Task not found.", []
        updated = await update_task(
            session,
            user_id=user_id,
            task_id=target_id,
            payload=TaskUpdateRequest(status="done"),
        )
        if updated is None:
            return "Task not found.", []
        return f"Marked task '{updated.title}' as done.", ["complete_task"]

    if intent == "delete_task":
        target_id, err = await _find_task_by_id_or_title(
            session,
            user_id=user_id,
            task_id=entities.get("task_id"),
            title=entities.get("title"),
        )
        if err or target_id is None:
            return err or "Task not found.", []
        deleted = await delete_task(session, user_id=user_id, task_id=target_id)
        if not deleted:
            return "Task not found.", []
        return "Deleted the task.", ["delete_task"]

    if intent == "create_reminder":
        try:
            scheduled_at = _parse_optional_dt(entities.get("scheduled_at_iso"))
        except ValueError:
            return "Could not parse the reminder time. Please specify a valid date and time.", []
        if scheduled_at is None:
            return "Please specify when you would like to be reminded.", []

        reminder = await create_reminder(
            session,
            user_id=user_id,
            payload=ReminderCreateRequest(
                title=str(entities["title"]),
                scheduled_at=scheduled_at,
                channel=entities.get("channel") or "fcm",
                is_urgent=bool(entities.get("is_urgent", False)),
                idempotency_key=f"agent-rem-{idempotency_seed}",
            ),
        )
        await enqueue_reminder_job(reminder.id, user_id, reminder.scheduled_at)
        return (
            f"Scheduled reminder '{reminder.title}' for {reminder.scheduled_at.isoformat()} "
            f"via {reminder.channel}.",
            ["create_reminder"],
        )

    if intent == "list_reminders":
        reminders = await list_reminders(session, user_id=user_id)
        if not reminders:
            return "You have no scheduled reminders.", ["list_reminders"]
        lines = [
            f"- [{r.status}] {r.title} at {r.scheduled_at.isoformat()}" for r in reminders[:10]
        ]
        return "Here are your reminders:\n" + "\n".join(lines), ["list_reminders"]

    if intent == "cancel_reminder":
        rem_id_raw = entities.get("reminder_id")
        rem_title = entities.get("title")
        target_rem_id: UUID | None = None
        if rem_id_raw:
            try:
                target_rem_id = UUID(str(rem_id_raw))
            except ValueError:
                return "Invalid reminder identifier format.", []
        elif rem_title:
            reminders = await list_reminders(session, user_id=user_id)
            matches = [r for r in reminders if str(rem_title).lower() in r.title.lower()]
            if not matches:
                return f"No reminder matching '{rem_title}' was found.", []
            if len(matches) > 1:
                return "Multiple reminders match that title; please be more specific.", []
            target_rem_id = matches[0].id
        if target_rem_id is None:
            return "Please specify which reminder to cancel.", []
        cancelled = await cancel_reminder(session, user_id=user_id, reminder_id=target_rem_id)
        if cancelled is None:
            return "Reminder not found.", []
        return f"Cancelled reminder '{cancelled.title}'.", ["cancel_reminder"]

    if intent == "save_memory":
        key = str(entities["memory_key"])
        val = str(entities["memory_value"])
        await SharedMemoryService.write_item(
            session,
            user_id=user_id,
            category="preferences",
            content={key: val},
            provenance="user",
            allowed_agents=["personal_assistant"],
        )
        return f"Saved preference '{key}' to your Personal Assistant memory.", ["save_memory"]

    if intent == "smalltalk":
        reply = entities.get("reply_text") or (
            "Hi! I can help manage your tasks, reminders, and preferences."
        )
        return str(reply), []

    return (
        "That capability is not enabled yet in this phase. Right now I can manage your tasks, "
        "reminders, and personal preferences.",
        [],
    )
