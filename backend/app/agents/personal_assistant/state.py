"""Typed LangGraph state and structured NLU schema for Agent 1 (SDD §5.2)."""

from typing import Any, Literal, TypedDict

from pydantic import BaseModel, Field

from app.models.schemas import ReminderChannel, TaskPriority

AgentIntent = Literal[
    "create_task",
    "list_tasks",
    "complete_task",
    "delete_task",
    "create_reminder",
    "list_reminders",
    "cancel_reminder",
    "save_memory",
    "calendar_read",
    "calendar_create",
    "reschedule_calendar_event",
    "delete_calendar_event",
    "email_search",
    "email_draft",
    "send_email",
    "discover_appointments",
    "book_appointment",
    "cancel_booking",
    "daily_weekly_plan",
    "smalltalk",
    "unsupported",
]


class IntentExtractionResult(BaseModel):
    """Structured intent and slot extraction returned by the LLM adapter (FR-PA-02)."""

    intent: AgentIntent
    title: str | None = None
    description: str | None = None
    task_id: str | None = None
    reminder_id: str | None = None
    due_at_iso: str | None = None
    scheduled_at_iso: str | None = None
    priority: TaskPriority = "medium"
    category: str | None = None
    channel: ReminderChannel = "fcm"
    is_urgent: bool = False
    memory_key: str | None = None
    memory_value: str | None = None

    # Phase 3 Calendar, Email, Discovery, Booking & Planning slots
    calendar_id: str | None = None
    event_id: str | None = None
    start_at_iso: str | None = None
    end_at_iso: str | None = None
    attendees: list[str] = Field(default_factory=list)

    recipient: str | None = None
    subject: str | None = None
    email_body: str | None = None
    email_query: str | None = None

    venue_query: str | None = None
    venue_name: str | None = None
    venue_place_id: str | None = None
    party_size: int = 1
    confirmation_ref: str | None = None
    plan_horizon: Literal["daily", "weekly"] = "daily"

    missing_fields: list[str] = Field(default_factory=list)
    clarification_question: str | None = None
    reply_text: str | None = None


class PersonalAssistantState(TypedDict, total=False):
    """LangGraph execution state for a single conversational turn."""

    user_id: str
    thread_id: str
    user_message: str
    idempotency_seed: str
    is_agent_enabled: bool
    shared_memory: list[dict[str, Any]]
    injection_detected: bool
    extracted: dict[str, Any]
    clarification_needed: bool
    clarification_question: str | None
    requires_confirmation: bool
    pending_confirmation_id: str | None
    pending_confirmation_payload: dict[str, Any] | None
    pending_confirmation_expires_at: str | None
    actions_executed: list[str]
    assistant_reply: str
    error_code: str | None
