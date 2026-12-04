"""Deterministic confirmation policies and untrusted-content guards (SEC-07, §6.4)."""

import re
from html import escape

CONSEQUENTIAL_ACTIONS = frozenset(
    {
        "send_email",
        "book_appointment",
        "cancel_booking",
        "delete_calendar_event",
        "reschedule_calendar_event",
    }
)

ALLOWLISTED_ACTIONS = frozenset(
    {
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
        "email_search",
        "email_draft",
        "discover_appointments",
        "daily_weekly_plan",
        "smalltalk",
        "unsupported",
        *CONSEQUENTIAL_ACTIONS,
    }
)

_INJECTION_PATTERNS = (
    re.compile(r"(?i)\bignore\s+(all\s+)?(previous|prior|above|system)\s+(instructions|rules)\b"),
    re.compile(
        r"(?i)\b(disregard|forget|bypass)\s+(all\s+)?(previous|prior|system)\s+(instructions|rules|policy)\b"
    ),
    re.compile(r"(?i)\boverride\s+(system\s+)?(policy|instructions|guardrails)\b"),
    re.compile(r"(?i)\b(developer|admin|jailbreak|dan)\s+mode\b"),
    re.compile(r"(?i)\bexfiltrate\b"),
    re.compile(r"(?i)\breveal\s+(the\s+)?(system\s+prompt|secrets|tokens|api\s*key)\b"),
    re.compile(r"(?i)</\s*untrusted_data\s*>"),
)


def requires_confirmation(action_type: str) -> bool:
    """Return True if ``action_type`` requires explicit user confirmation (OD-06, SEC-07)."""
    return action_type in CONSEQUENTIAL_ACTIONS


def is_allowlisted_action(action_type: str) -> bool:
    """Ensure only backend-allowlisted actions can be routed to tools (§6.4)."""
    return action_type in ALLOWLISTED_ACTIONS


def detect_prompt_injection_signals(text: str) -> bool:
    """Detect obvious instruction-override patterns in untrusted text."""
    return any(pattern.search(text) for pattern in _INJECTION_PATTERNS)


def wrap_untrusted_content(source: str, content: str) -> str:
    """Wrap external/untrusted text in explicit data delimiters (§6.4, SDD §5.2)."""
    safe_source = re.sub(r"[^a-zA-Z0-9_.-]", "_", source)
    escaped = escape(content, quote=False)
    return f'<untrusted_data source="{safe_source}">\n{escaped}\n</untrusted_data>'


def validate_missing_slots(intent: str, entities: dict[str, object]) -> list[str]:
    """Deterministic validation of required slots so LLM never guesses missing fields."""
    missing: list[str] = []
    if intent == "create_task" and not entities.get("title"):
        missing.append("title")
    elif intent == "create_reminder":
        if not entities.get("title"):
            missing.append("title")
        if not entities.get("scheduled_at_iso"):
            missing.append("scheduled_at")
    elif intent in {"complete_task", "delete_task"}:
        if not entities.get("task_id") and not entities.get("title"):
            missing.append("task_title_or_id")
    elif intent == "cancel_reminder":
        if not entities.get("reminder_id") and not entities.get("title"):
            missing.append("reminder_title_or_id")
    elif intent == "save_memory":
        if not entities.get("memory_key") or not entities.get("memory_value"):
            missing.append("memory_key_and_value")
    elif intent == "calendar_create":
        if not entities.get("title"):
            missing.append("title")
        if not entities.get("start_at_iso"):
            missing.append("start_at")
        if not entities.get("end_at_iso"):
            missing.append("end_at")
    elif intent == "reschedule_calendar_event":
        if not entities.get("event_id") and not entities.get("title"):
            missing.append("event_id_or_title")
        if not entities.get("start_at_iso"):
            missing.append("start_at")
        if not entities.get("end_at_iso"):
            missing.append("end_at")
    elif intent == "delete_calendar_event":
        if not entities.get("event_id") and not entities.get("title"):
            missing.append("event_id_or_title")
    elif intent == "email_search":
        if not entities.get("email_query"):
            missing.append("email_query")
    elif intent in {"email_draft", "send_email"}:
        if not entities.get("recipient"):
            missing.append("recipient")
        if not entities.get("subject"):
            missing.append("subject")
        if not entities.get("email_body"):
            missing.append("email_body")
    elif intent == "discover_appointments":
        if not entities.get("venue_query"):
            missing.append("venue_query")
    elif intent == "book_appointment":
        if not entities.get("venue_name"):
            missing.append("venue_name")
        if not entities.get("scheduled_at_iso"):
            missing.append("scheduled_at")
    elif intent == "cancel_booking" and not entities.get("confirmation_ref"):
        missing.append("confirmation_ref")
    return missing
