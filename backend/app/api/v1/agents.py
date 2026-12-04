"""Agent 1 Personal Assistant REST endpoints (SDD §6, FR-PA-01, FR-PA-20, SEC-07)."""

from typing import Annotated
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.personal_assistant.graph import (
    list_thread_messages,
    resolve_pending_confirmation,
    run_personal_assistant_turn,
)
from app.core.audit import record_audit_event
from app.core.auth import get_current_user
from app.core.database import get_db_session
from app.llm.base import BaseLLMProvider
from app.llm.factory import get_llm_provider
from app.models.schemas import (
    AgentMessageRequest,
    AgentMessageResponse,
    AgentStateResponse,
    AgentStateUpdateRequest,
    ChatMessageResponse,
    ConfirmationDecisionRequest,
    ConfirmationDecisionResponse,
)
from app.models.user import AgentState, User

router = APIRouter(prefix="/agents/personal-assistant", tags=["personal-assistant"])


def get_agent_llm_provider() -> BaseLLMProvider:
    """FastAPI dependency returning the configured LLM adapter (overridable in tests)."""
    return get_llm_provider(tier="fast")


def get_external_http_client() -> httpx.AsyncClient | None:
    """FastAPI dependency allowing injection of a test HTTPX client for provider calls."""
    return None


@router.post("/messages", response_model=AgentMessageResponse)
async def send_agent_message(
    payload: AgentMessageRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    llm_provider: Annotated[BaseLLMProvider, Depends(get_agent_llm_provider)],
    http_client: Annotated[httpx.AsyncClient | None, Depends(get_external_http_client)],
) -> AgentMessageResponse:
    """Send a conversational message to Agent 1 and receive reply/clarification/confirmation."""
    return await run_personal_assistant_turn(
        session,
        user_id=current_user.id,
        message=payload.message,
        thread_id=payload.thread_id,
        llm_provider=llm_provider,
        http_client=http_client,
    )


@router.get("/threads/{thread_id}/messages", response_model=list[ChatMessageResponse])
async def get_thread_history(
    thread_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[ChatMessageResponse]:
    """Fetch conversational message history for a user-owned thread."""
    messages = await list_thread_messages(session, user_id=current_user.id, thread_id=thread_id)
    return [ChatMessageResponse.model_validate(msg) for msg in messages]


@router.post(
    "/confirmations/{confirmation_id}",
    response_model=ConfirmationDecisionResponse,
)
async def decide_confirmation(
    confirmation_id: UUID,
    payload: ConfirmationDecisionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    http_client: Annotated[httpx.AsyncClient | None, Depends(get_external_http_client)],
) -> ConfirmationDecisionResponse:
    """Approve or reject a pending consequential action scoped to the authenticated user."""
    result = await resolve_pending_confirmation(
        session,
        user_id=current_user.id,
        confirmation_id=confirmation_id,
        decision=payload.decision,
        http_client=http_client,
    )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pending confirmation not found.",
        )
    return result


@router.patch("/state", response_model=AgentStateResponse)
async def update_personal_assistant_state(
    payload: AgentStateUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AgentStateResponse:
    """Enable or disable Agent 1 for the authenticated user (FR-PA-20)."""
    stmt = select(AgentState).where(
        AgentState.user_id == current_user.id,
        AgentState.agent_key == "personal_assistant",
    )
    state = (await session.execute(stmt)).scalar_one_or_none()
    if state is None:
        state = AgentState(
            user_id=current_user.id,
            agent_key="personal_assistant",
            is_enabled=payload.is_enabled,
        )
        session.add(state)
    else:
        state.is_enabled = payload.is_enabled
    await session.flush()

    await record_audit_event(
        session,
        actor="user",
        action_type="agent.state_updated",
        result="success",
        user_id=current_user.id,
        resource_type="agent_state",
        resource_id=str(state.id),
        metadata={"agent_key": "personal_assistant", "is_enabled": payload.is_enabled},
    )
    return AgentStateResponse.model_validate(state)
