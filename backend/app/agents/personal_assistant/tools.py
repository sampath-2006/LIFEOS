"""Allowlisted backend tool wrappers for Agent 1 (strictly user_id-scoped)."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authz import AuthorizationError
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
from app.integrations.base import ProviderIntegrationError
from app.integrations.booking.sandbox_partner import SandboxBookingAdapter
from app.integrations.gmail import GmailAdapter
from app.integrations.google_calendar import GoogleCalendarAdapter, detect_calendar_conflicts
from app.integrations.google_maps import GoogleMapsPlacesAdapter
from app.models.calendar_booking import CalendarEventRef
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


async def _resolve_calendar_event_id(
    session: AsyncSession,
    *,
    user_id: UUID,
    calendar_id: str | None,
    event_id: str | None,
    title: str | None,
) -> tuple[str, str | None, str | None]:
    cal_id = calendar_id or "primary"
    if event_id:
        return cal_id, event_id, None
    if not title:
        return cal_id, None, "Event ID or title is required."
    stmt = select(CalendarEventRef).where(
        CalendarEventRef.user_id == user_id,
        CalendarEventRef.sync_state != "deleted",
    )
    refs = list((await session.execute(stmt)).scalars().all())
    matches = [r for r in refs if title.strip().lower() in r.title.lower()]
    if not matches:
        return cal_id, None, f"No synced calendar event matching '{title}' was found."
    if len(matches) > 1:
        return cal_id, None, f"Multiple events match '{title}'; please specify which one."
    return matches[0].provider_calendar_id, matches[0].provider_event_id, None


async def execute_allowlisted_tool(
    session: AsyncSession,
    *,
    user_id: UUID,
    intent: str,
    entities: dict[str, Any],
    idempotency_seed: str,
    http_client: httpx.AsyncClient | None = None,
) -> tuple[str, list[str]]:
    """Execute a non-gated allowlisted tool scoped strictly to ``user_id``."""
    try:
        return await _dispatch_allowlisted_tool(
            session,
            user_id=user_id,
            intent=intent,
            entities=entities,
            idempotency_seed=idempotency_seed,
            http_client=http_client,
        )
    except (ProviderIntegrationError, AuthorizationError) as exc:
        return str(exc), []


async def _dispatch_allowlisted_tool(
    session: AsyncSession,
    *,
    user_id: UUID,
    intent: str,
    entities: dict[str, Any],
    idempotency_seed: str,
    http_client: httpx.AsyncClient | None,
) -> tuple[str, list[str]]:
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

    if intent == "calendar_read":
        cal = GoogleCalendarAdapter(session, user_id=user_id, http_client=http_client)
        now = datetime.now(UTC)
        time_min = _parse_optional_dt(entities.get("start_at_iso")) or now
        time_max = _parse_optional_dt(entities.get("end_at_iso")) or (now + timedelta(days=7))
        events = await cal.list_events_across_selected_calendars(
            time_min=time_min, time_max=time_max
        )
        if not events:
            return "No upcoming calendar events found in that window.", ["calendar_read"]
        lines = [
            f"- {ev.title} ({ev.start_at.isoformat()} -> {ev.end_at.isoformat()})"
            for ev in events[:10]
        ]
        return "Here is your schedule:\n" + "\n".join(lines), ["calendar_read"]

    if intent == "calendar_create":
        cal = GoogleCalendarAdapter(session, user_id=user_id, http_client=http_client)
        start_at = _parse_optional_dt(entities.get("start_at_iso"))
        end_at = _parse_optional_dt(entities.get("end_at_iso"))
        if start_at is None or end_at is None:
            return "Please provide both start and end times for the calendar event.", []
        existing = await cal.list_events_across_selected_calendars(
            time_min=start_at - timedelta(hours=1),
            time_max=end_at + timedelta(hours=1),
        )
        conflicts = detect_calendar_conflicts(existing, start_at=start_at, end_at=end_at)
        created = await cal.create_event(
            calendar_id=str(entities.get("calendar_id") or "primary"),
            title=str(entities["title"]),
            start_at=start_at,
            end_at=end_at,
            description=entities.get("description"),
            attendees=list(entities.get("attendees") or []),
        )
        conflict_note = f" Note: this overlaps with '{conflicts[0].title}'." if conflicts else ""
        return (
            f"Created calendar event '{created.title}' ({created.start_at.isoformat()})."
            f"{conflict_note}",
            ["calendar_create"],
        )

    if intent == "email_search":
        gmail = GmailAdapter(session, user_id=user_id, http_client=http_client)
        messages = await gmail.search_messages(query=str(entities["email_query"]), max_results=5)
        if not messages:
            return "No matching emails were found.", ["email_search"]
        lines = [f"- From {m.sender} | Subject: {m.subject}" for m in messages]
        return "Found matching emails:\n" + "\n".join(lines), ["email_search"]

    if intent == "email_draft":
        gmail = GmailAdapter(session, user_id=user_id, http_client=http_client)
        draft = await gmail.create_draft(
            recipient=str(entities["recipient"]),
            subject=str(entities["subject"]),
            body=str(entities["email_body"]),
        )
        return (
            f"Created email draft '{draft.subject}' for {draft.recipient} "
            f"(draft ID: {draft.draft_id}).",
            ["email_draft"],
        )

    if intent == "discover_appointments":
        places = GoogleMapsPlacesAdapter(http_client=http_client)
        candidates = await places.search_places(query=str(entities["venue_query"]), max_results=5)
        if not candidates:
            return "No matching venues or providers were found.", ["discover_appointments"]
        lines = [
            f"- {c.name} ({c.formatted_address})"
            + (f" | rating: {c.rating}" if c.rating is not None else "")
            for c in candidates
        ]
        return "Here are relevant options:\n" + "\n".join(lines), ["discover_appointments"]

    if intent == "daily_weekly_plan":
        horizon = str(entities.get("plan_horizon") or "daily")
        days = 7 if horizon == "weekly" else 1
        now = datetime.now(UTC)
        tasks = await list_tasks(session, user_id=user_id, status_filter="todo")
        reminders = await list_reminders(session, user_id=user_id, status_filter="pending")
        events_summary = "Calendar not connected."
        try:
            cal = GoogleCalendarAdapter(session, user_id=user_id, http_client=http_client)
            events = await cal.list_events_across_selected_calendars(
                time_min=now, time_max=now + timedelta(days=days)
            )
            events_summary = (
                ", ".join(
                    f"{e.title} ({e.start_at.strftime('%Y-%m-%d %H:%M')})" for e in events[:5]
                )
                or "No scheduled events"
            )
        except (ProviderIntegrationError, AuthorizationError):
            pass

        task_summary = ", ".join(t.title for t in tasks[:5]) or "No open tasks"
        rem_summary = ", ".join(r.title for r in reminders[:5]) or "No pending reminders"
        return (
            f"{horizon.capitalize()} plan:\n"
            f"- Calendar: {events_summary}\n"
            f"- Tasks: {task_summary}\n"
            f"- Reminders: {rem_summary}",
            ["daily_weekly_plan"],
        )

    if intent == "smalltalk":
        reply = entities.get("reply_text") or (
            "Hi! I can help manage your calendar, emails, tasks, reminders, and bookings."
        )
        return str(reply), []

    return (
        "That capability belongs to another LIFEOS agent or is not supported by "
        "Personal Assistant.",
        [],
    )


async def execute_confirmed_action(
    session: AsyncSession,
    *,
    user_id: UUID,
    action_type: str,
    payload_summary: dict[str, Any],
    confirmation_id: UUID,
    http_client: httpx.AsyncClient | None = None,
    simulate_uncertain_booking: bool = False,
) -> tuple[str, str, list[str]]:
    """Execute a confirmation-gated action strictly after explicit approval (SEC-07, OD-06)."""
    try:
        if action_type == "send_email":
            gmail = GmailAdapter(session, user_id=user_id, http_client=http_client)
            msg_id = await gmail.send_message(
                recipient=str(payload_summary["recipient"]),
                subject=str(payload_summary["subject"]),
                body=str(payload_summary["email_body"]),
            )
            return (
                "approved",
                f"Email sent to {payload_summary['recipient']} (message ID: {msg_id}).",
                ["send_email"],
            )

        if action_type == "delete_calendar_event":
            cal = GoogleCalendarAdapter(session, user_id=user_id, http_client=http_client)
            cal_id, ev_id, err = await _resolve_calendar_event_id(
                session,
                user_id=user_id,
                calendar_id=payload_summary.get("calendar_id"),
                event_id=payload_summary.get("event_id"),
                title=payload_summary.get("title"),
            )
            if err or ev_id is None:
                return "failed", err or "Calendar event not found.", []
            await cal.delete_event(calendar_id=cal_id, event_id=ev_id)
            return "approved", f"Deleted calendar event '{ev_id}'.", ["delete_calendar_event"]

        if action_type == "reschedule_calendar_event":
            cal = GoogleCalendarAdapter(session, user_id=user_id, http_client=http_client)
            cal_id, ev_id, err = await _resolve_calendar_event_id(
                session,
                user_id=user_id,
                calendar_id=payload_summary.get("calendar_id"),
                event_id=payload_summary.get("event_id"),
                title=payload_summary.get("title"),
            )
            if err or ev_id is None:
                return "failed", err or "Calendar event not found.", []
            start_at = _parse_optional_dt(payload_summary.get("start_at_iso"))
            end_at = _parse_optional_dt(payload_summary.get("end_at_iso"))
            updated = await cal.update_event(
                calendar_id=cal_id,
                event_id=ev_id,
                title=payload_summary.get("title"),
                start_at=start_at,
                end_at=end_at,
            )
            return (
                "approved",
                f"Rescheduled '{updated.title}' to {updated.start_at.isoformat()}.",
                ["reschedule_calendar_event"],
            )

        if action_type == "book_appointment":
            adapter = SandboxBookingAdapter(
                session, user_id=user_id, simulate_uncertain=simulate_uncertain_booking
            )
            scheduled_at = _parse_optional_dt(payload_summary.get("scheduled_at_iso"))
            if scheduled_at is None:
                return "failed", "Missing booking date/time.", []
            _, outcome = await adapter.create_booking(
                venue_name=str(payload_summary["venue_name"]),
                venue_place_id=payload_summary.get("venue_place_id"),
                scheduled_at=scheduled_at,
                party_size=int(payload_summary.get("party_size") or 1),
                idempotency_key=f"conf-book-{confirmation_id}",
            )
            if outcome.status == "confirmed":
                return (
                    "approved",
                    f"Booking confirmed at {payload_summary['venue_name']} "
                    f"(Ref: {outcome.confirmation_ref}). {outcome.provider_terms or ''}".strip(),
                    ["book_appointment"],
                )
            return (
                "uncertain",
                f"Booking status is uncertain ({outcome.error_detail or 'no confirmation'}). "
                "Please check status before retrying.",
                [],
            )

        if action_type == "cancel_booking":
            adapter = SandboxBookingAdapter(session, user_id=user_id)
            outcome = await adapter.cancel_booking(
                confirmation_ref=str(payload_summary["confirmation_ref"]),
                idempotency_key=f"conf-cancel-{confirmation_id}",
            )
            if outcome.status == "cancelled":
                return (
                    "approved",
                    f"Cancelled booking {outcome.confirmation_ref}.",
                    ["cancel_booking"],
                )
            return "failed", outcome.error_detail or "Could not cancel booking.", []
    except (ProviderIntegrationError, AuthorizationError) as exc:
        return "failed", str(exc), []

    return "failed", f"Unsupported confirmation action '{action_type}'.", []
