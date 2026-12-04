"""Compiled LangGraph StateGraph and turn/confirmation orchestration for Agent 1."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import httpx
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.personal_assistant.nodes import (
    guardrail_lifecycle_node,
    idempotent_execution_audit_node,
    intent_slot_filling_node,
    policy_confirmation_gate_node,
    untrusted_content_isolation_node,
)
from app.agents.personal_assistant.state import PersonalAssistantState
from app.agents.personal_assistant.tools import execute_confirmed_action
from app.core.audit import record_audit_event
from app.core.authz import AgentDisabledError, fetch_user_owned, require_agent_enabled
from app.llm.base import BaseLLMProvider
from app.models.agent import ChatMessage, PendingConfirmation
from app.models.schemas import (
    AgentMessageResponse,
    ConfirmationDecision,
    ConfirmationDecisionResponse,
    PendingConfirmationCard,
)


def _route_after_guardrail(state: PersonalAssistantState) -> str:
    return "intent_slot_filling" if state.get("is_agent_enabled") else END


def _route_after_intent(state: PersonalAssistantState) -> str:
    if state.get("error_code") or state.get("clarification_needed"):
        return END
    return "untrusted_content_isolation"


def _route_after_isolation(state: PersonalAssistantState) -> str:
    if state.get("error_code"):
        return END
    return "policy_confirmation_gate"


def _route_after_policy(state: PersonalAssistantState) -> str:
    if state.get("requires_confirmation"):
        return END
    return "idempotent_execution_audit"


def build_personal_assistant_graph() -> Any:
    """Build and compile the deterministic 5-node LangGraph workflow."""
    builder = StateGraph(PersonalAssistantState)
    builder.add_node("guardrail_lifecycle", guardrail_lifecycle_node)
    builder.add_node("intent_slot_filling", intent_slot_filling_node)
    builder.add_node("untrusted_content_isolation", untrusted_content_isolation_node)
    builder.add_node("policy_confirmation_gate", policy_confirmation_gate_node)
    builder.add_node("idempotent_execution_audit", idempotent_execution_audit_node)

    builder.add_edge(START, "guardrail_lifecycle")
    builder.add_conditional_edges(
        "guardrail_lifecycle",
        _route_after_guardrail,
        {"intent_slot_filling": "intent_slot_filling", END: END},
    )
    builder.add_conditional_edges(
        "intent_slot_filling",
        _route_after_intent,
        {"untrusted_content_isolation": "untrusted_content_isolation", END: END},
    )
    builder.add_conditional_edges(
        "untrusted_content_isolation",
        _route_after_isolation,
        {"policy_confirmation_gate": "policy_confirmation_gate", END: END},
    )
    builder.add_conditional_edges(
        "policy_confirmation_gate",
        _route_after_policy,
        {"idempotent_execution_audit": "idempotent_execution_audit", END: END},
    )
    builder.add_edge("idempotent_execution_audit", END)
    return builder.compile(checkpointer=MemorySaver())


_COMPILED_GRAPH = build_personal_assistant_graph()


async def run_personal_assistant_turn(
    session: AsyncSession,
    *,
    user_id: UUID,
    message: str,
    thread_id: str | None = None,
    llm_provider: BaseLLMProvider | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> AgentMessageResponse:
    """Execute one conversational turn through Agent 1 and persist chat history."""
    active_thread = thread_id.strip() if thread_id else f"pa-{uuid4().hex[:16]}"
    turn_seed = uuid4().hex

    user_msg = ChatMessage(
        user_id=user_id,
        thread_id=active_thread,
        role="user",
        content=message.strip(),
        clarification_needed=False,
    )
    session.add(user_msg)
    await session.flush()

    initial_state: PersonalAssistantState = {
        "user_id": str(user_id),
        "thread_id": active_thread,
        "user_message": message.strip(),
        "idempotency_seed": turn_seed,
    }
    config: RunnableConfig = {
        "configurable": {
            "thread_id": f"{user_id}:{active_thread}",
            "db_session": session,
            "llm_provider": llm_provider,
            "http_client": http_client,
        }
    }
    final_state: dict[str, Any] = await _COMPILED_GRAPH.ainvoke(initial_state, config=config)

    confirmation_card: PendingConfirmationCard | None = None
    confirmation_uuid: UUID | None = None
    if final_state.get("requires_confirmation") and final_state.get("pending_confirmation_id"):
        confirmation_uuid = UUID(str(final_state["pending_confirmation_id"]))
        confirmation_card = PendingConfirmationCard(
            id=confirmation_uuid,
            action_type=str(final_state["pending_confirmation_payload"]["action_type"]),
            payload_summary=dict(final_state["pending_confirmation_payload"]),
            status="pending",
            expires_at=datetime.fromisoformat(str(final_state["pending_confirmation_expires_at"])),
        )

    reply_text = str(final_state.get("assistant_reply") or "Done.")
    clarification_needed = bool(final_state.get("clarification_needed", False))
    assistant_msg = ChatMessage(
        user_id=user_id,
        thread_id=active_thread,
        role="assistant",
        content=reply_text,
        clarification_needed=clarification_needed,
        confirmation_id=confirmation_uuid,
    )
    session.add(assistant_msg)
    await session.flush()

    return AgentMessageResponse(
        thread_id=active_thread,
        reply=reply_text,
        clarification_needed=clarification_needed,
        confirmation=confirmation_card,
        actions_executed=list(final_state.get("actions_executed", [])),
    )


async def list_thread_messages(
    session: AsyncSession,
    *,
    user_id: UUID,
    thread_id: str,
) -> list[ChatMessage]:
    """Return user-owned chat history for ``thread_id`` ordered chronologically."""
    stmt = (
        select(ChatMessage)
        .where(ChatMessage.user_id == user_id, ChatMessage.thread_id == thread_id)
        .order_by(ChatMessage.created_at.asc())
    )
    return list((await session.execute(stmt)).scalars().all())


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


async def resolve_pending_confirmation(
    session: AsyncSession,
    *,
    user_id: UUID,
    confirmation_id: UUID,
    decision: ConfirmationDecision,
    http_client: httpx.AsyncClient | None = None,
    simulate_uncertain_booking: bool = False,
) -> ConfirmationDecisionResponse | None:
    """Resolve and execute an explicit user confirmation request (SEC-07, OD-06)."""
    confirmation = await fetch_user_owned(
        session, PendingConfirmation, record_id=confirmation_id, user_id=user_id
    )
    if confirmation is None:
        return None

    try:
        await require_agent_enabled(session, user_id=user_id, agent_key="personal_assistant")
    except AgentDisabledError:
        return ConfirmationDecisionResponse(
            confirmation_id=confirmation.id,
            status=confirmation.status,
            reply="Personal Assistant is currently disabled; cannot proceed.",
            actions_executed=[],
        )

    if confirmation.status != "pending":
        return ConfirmationDecisionResponse(
            confirmation_id=confirmation.id,
            status=confirmation.status,
            reply=f"Confirmation was already {confirmation.status}.",
            actions_executed=[],
        )

    now = datetime.now(UTC)
    if _as_utc(confirmation.expires_at) <= now:
        confirmation.status = "expired"
        confirmation.resolved_at = now
        await session.flush()
        return ConfirmationDecisionResponse(
            confirmation_id=confirmation.id,
            status="expired",
            reply="This confirmation request has expired. Please submit the request again.",
            actions_executed=[],
        )

    confirmation.resolved_at = now
    if decision == "reject":
        confirmation.status = "rejected"
        await record_audit_event(
            session,
            actor="user",
            action_type="agent.confirmation_rejected",
            result="rejected",
            user_id=user_id,
            resource_type="pending_confirmation",
            resource_id=str(confirmation.id),
        )
        await session.flush()
        return ConfirmationDecisionResponse(
            confirmation_id=confirmation.id,
            status="rejected",
            reply="Action cancelled as requested.",
            actions_executed=[],
        )

    outcome_status, reply, executed = await execute_confirmed_action(
        session,
        user_id=user_id,
        action_type=confirmation.action_type,
        payload_summary=dict(confirmation.payload_summary),
        confirmation_id=confirmation.id,
        http_client=http_client,
        simulate_uncertain_booking=simulate_uncertain_booking,
    )
    confirmation.status = outcome_status
    await record_audit_event(
        session,
        actor="user",
        action_type="agent.confirmation_approved",
        result=outcome_status,
        user_id=user_id,
        resource_type="pending_confirmation",
        resource_id=str(confirmation.id),
        metadata={"action_type": confirmation.action_type, "executed": executed},
    )
    await session.flush()
    return ConfirmationDecisionResponse(
        confirmation_id=confirmation.id,
        status=outcome_status,
        reply=reply,
        actions_executed=executed,
    )
