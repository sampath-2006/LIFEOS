"""Five-node LangGraph workflow implementation for Agent 1 (SDD §5.2)."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx
from langchain_core.runnables import RunnableConfig
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.personal_assistant.policies import (
    detect_prompt_injection_signals,
    is_allowlisted_action,
    requires_confirmation,
    validate_missing_slots,
    wrap_untrusted_content,
)
from app.agents.personal_assistant.prompts.system import INTENT_SYSTEM_PROMPT
from app.agents.personal_assistant.state import IntentExtractionResult, PersonalAssistantState
from app.agents.personal_assistant.tools import execute_allowlisted_tool
from app.config import get_settings
from app.core.audit import record_audit_event
from app.core.authz import AgentDisabledError, require_agent_enabled
from app.core.memory import SharedMemoryService
from app.llm.base import BaseLLMProvider, LLMMessage, LLMProviderError
from app.llm.factory import get_llm_provider, record_llm_telemetry
from app.models.agent import PendingConfirmation


def _get_session(config: RunnableConfig) -> AsyncSession:
    configurable = config.get("configurable", {})
    session = configurable.get("db_session")
    if not isinstance(session, AsyncSession):
        raise RuntimeError("db_session must be supplied in LangGraph RunnableConfig.")
    return session


def _get_llm(config: RunnableConfig) -> BaseLLMProvider:
    configurable = config.get("configurable", {})
    provider = configurable.get("llm_provider")
    if isinstance(provider, BaseLLMProvider):
        return provider
    return get_llm_provider(tier="fast")


def _get_http_client(config: RunnableConfig) -> httpx.AsyncClient | None:
    configurable = config.get("configurable", {})
    client = configurable.get("http_client")
    return client if isinstance(client, httpx.AsyncClient) else None


async def guardrail_lifecycle_node(
    state: PersonalAssistantState, config: RunnableConfig
) -> PersonalAssistantState:
    """Node 1: Enforce Agent 1 enable/disable state and load user-scoped memory (FR-PA-19, 20)."""
    session = _get_session(config)
    user_id = UUID(state["user_id"])

    try:
        await require_agent_enabled(session, user_id=user_id, agent_key="personal_assistant")
    except AgentDisabledError:
        await record_audit_event(
            session,
            actor="system",
            action_type="agent.blocked_disabled",
            result="denied",
            user_id=user_id,
        )
        return {
            "is_agent_enabled": False,
            "assistant_reply": (
                "Personal Assistant is currently disabled in your settings. Enable it to continue."
            ),
            "error_code": "agent_disabled",
        }

    memory_items = await SharedMemoryService.read_items(
        session, user_id=user_id, agent_key="personal_assistant"
    )
    memory_summary = [{"category": item.category, "content": item.content} for item in memory_items]
    injection_found = detect_prompt_injection_signals(state["user_message"])

    return {
        "is_agent_enabled": True,
        "shared_memory": memory_summary,
        "injection_detected": injection_found,
        "actions_executed": [],
    }


async def intent_slot_filling_node(
    state: PersonalAssistantState, config: RunnableConfig
) -> PersonalAssistantState:
    """Node 2: Classify intent and extract slots via BaseLLMProvider (FR-PA-02, §5.1)."""
    session = _get_session(config)
    user_id = UUID(state["user_id"])
    llm = _get_llm(config)

    memory_block = wrap_untrusted_content("shared_memory", str(state.get("shared_memory", [])))
    user_block = wrap_untrusted_content("user_input", state["user_message"])
    messages = [
        LLMMessage(role="system", content=INTENT_SYSTEM_PROMPT),
        LLMMessage(
            role="user",
            content=(
                f"Current UTC time: {datetime.now(UTC).isoformat()}\n"
                f"User memory context:\n{memory_block}\n\n"
                f"User message:\n{user_block}"
            ),
        ),
    ]

    try:
        extracted, llm_response = await llm.structured_output(messages, IntentExtractionResult)
        await record_llm_telemetry(
            session,
            user_id=user_id,
            provider=llm_response.provider,
            model_id=llm_response.model_id,
            latency_ms=llm_response.usage.latency_ms,
            prompt_tokens=llm_response.usage.prompt_tokens,
            completion_tokens=llm_response.usage.completion_tokens,
            outcome="success",
        )
    except LLMProviderError as exc:
        await record_llm_telemetry(
            session,
            user_id=user_id,
            provider=llm.provider_name,
            model_id=llm.model_id,
            latency_ms=1,
            outcome="error",
            error_category=exc.error_category,
        )
        return {
            "error_code": exc.error_category,
            "clarification_needed": False,
            "assistant_reply": (
                "The assistant language service is currently unavailable. "
                "Please check backend LLM configuration or try again shortly."
            ),
        }

    extracted_dict: dict[str, Any] = extracted.model_dump()
    missing = set(extracted.missing_fields) | set(
        validate_missing_slots(extracted.intent, extracted_dict)
    )
    if missing:
        question = extracted.clarification_question or (
            f"Could you provide the missing details ({', '.join(sorted(missing))})?"
        )
        return {
            "extracted": extracted_dict,
            "clarification_needed": True,
            "clarification_question": question,
            "assistant_reply": question,
        }

    return {
        "extracted": extracted_dict,
        "clarification_needed": False,
        "clarification_question": None,
    }


async def untrusted_content_isolation_node(
    state: PersonalAssistantState, config: RunnableConfig
) -> PersonalAssistantState:
    """Node 3: Validate tool allowlist and block injection-driven escalation (§6.4)."""
    session = _get_session(config)
    user_id = UUID(state["user_id"])
    extracted = state.get("extracted", {})
    intent = str(extracted.get("intent", "unsupported"))

    if state.get("injection_detected"):
        await record_audit_event(
            session,
            actor="system",
            action_type="agent.prompt_injection_flagged",
            result="blocked",
            user_id=user_id,
            metadata={"intent": intent},
        )
        return {
            "error_code": "prompt_injection_blocked",
            "assistant_reply": (
                "I detected instruction-override text and blocked unsafe execution. "
                "Please state your task or reminder request plainly."
            ),
        }

    if not is_allowlisted_action(intent):
        return {
            "error_code": "action_not_allowlisted",
            "assistant_reply": "That action is not permitted by backend policy.",
        }
    return {}


async def policy_confirmation_gate_node(
    state: PersonalAssistantState, config: RunnableConfig
) -> PersonalAssistantState:
    """Node 4: Require deterministic user confirmation for consequential actions (SEC-07)."""
    session = _get_session(config)
    user_id = UUID(state["user_id"])
    extracted = state.get("extracted", {})
    intent = str(extracted.get("intent", "unsupported"))

    if not requires_confirmation(intent):
        return {"requires_confirmation": False}

    settings = get_settings()
    expires_at = datetime.now(UTC) + timedelta(minutes=settings.agent_confirmation_ttl_minutes)
    payload_summary = {
        "action_type": intent,
        "title": extracted.get("title"),
        "description": extracted.get("description"),
        "recipient": extracted.get("recipient"),
        "subject": extracted.get("subject"),
        "email_body": extracted.get("email_body"),
        "calendar_id": extracted.get("calendar_id"),
        "event_id": extracted.get("event_id"),
        "start_at_iso": extracted.get("start_at_iso"),
        "end_at_iso": extracted.get("end_at_iso"),
        "venue_name": extracted.get("venue_name"),
        "venue_place_id": extracted.get("venue_place_id"),
        "scheduled_at_iso": extracted.get("scheduled_at_iso"),
        "party_size": extracted.get("party_size"),
        "confirmation_ref": extracted.get("confirmation_ref"),
    }
    confirmation = PendingConfirmation(
        user_id=user_id,
        thread_id=state["thread_id"],
        action_type=intent,
        payload_summary=payload_summary,
        status="pending",
        expires_at=expires_at,
    )
    session.add(confirmation)
    await session.flush()

    await record_audit_event(
        session,
        actor="system",
        action_type="agent.confirmation_requested",
        result="pending",
        user_id=user_id,
        resource_type="pending_confirmation",
        resource_id=str(confirmation.id),
        metadata={"action_type": intent},
    )

    return {
        "requires_confirmation": True,
        "pending_confirmation_id": str(confirmation.id),
        "pending_confirmation_payload": payload_summary,
        "pending_confirmation_expires_at": expires_at.isoformat(),
        "assistant_reply": (
            f"Please confirm before I perform '{intent}'. "
            "Use the confirmation card to approve or reject."
        ),
    }


async def idempotent_execution_audit_node(
    state: PersonalAssistantState, config: RunnableConfig
) -> PersonalAssistantState:
    """Node 5: Execute allowlisted backend tool idempotently and record audit trail (FR-PA-21)."""
    session = _get_session(config)
    user_id = UUID(state["user_id"])
    extracted = state.get("extracted", {})
    intent = str(extracted.get("intent", "unsupported"))

    reply, actions = await execute_allowlisted_tool(
        session,
        user_id=user_id,
        intent=intent,
        entities=extracted,
        idempotency_seed=state["idempotency_seed"],
        http_client=_get_http_client(config),
    )

    if actions:
        await record_audit_event(
            session,
            actor="personal_assistant",
            action_type=f"agent.{intent}",
            result="success",
            user_id=user_id,
            metadata={"actions": actions},
        )

    return {
        "actions_executed": actions,
        "assistant_reply": reply,
    }
