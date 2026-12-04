"""API Integration Center, OAuth connect/disconnect, and WhatsApp link routes (SDD §4.3, §6)."""

from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.agents import get_external_http_client
from app.core.audit import record_audit_event
from app.core.auth import get_current_user
from app.core.database import get_db_session
from app.integrations.base import ProviderIntegrationError
from app.integrations.google_oauth import create_google_oauth_request, exchange_google_code
from app.integrations.registry import IntegrationRegistry
from app.integrations.whatsapp import normalize_phone_number
from app.models.calendar_booking import WhatsAppLink
from app.models.integration import IntegrationConnection
from app.models.schemas import (
    IntegrationStatusResponse,
    OAuthCallbackResponse,
    OAuthConnectResponse,
    WhatsAppLinkRequest,
    WhatsAppLinkResponse,
)
from app.models.user import User

router = APIRouter(prefix="/integrations", tags=["integrations"])


@router.get("/status", response_model=IntegrationStatusResponse)
async def get_integration_status(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> IntegrationStatusResponse:
    """Return Integration Center status for the authenticated user without secrets (§4.3)."""
    return await IntegrationRegistry.get_status_for_user(session, user_id=current_user.id)


@router.post("/{provider}/connect", response_model=OAuthConnectResponse)
async def initiate_provider_connect(
    provider: str,
    current_user: Annotated[User, Depends(get_current_user)],
) -> OAuthConnectResponse:
    """Initiate OAuth 2.0 PKCE authorization for a supported external provider."""
    if provider != "google":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"OAuth connect is not supported for provider '{provider}'.",
        )
    try:
        auth_url, state = create_google_oauth_request(user_id=current_user.id)
    except ProviderIntegrationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    return OAuthConnectResponse(provider="google", authorization_url=auth_url, state=state)


@router.get("/{provider}/callback", response_model=OAuthCallbackResponse)
async def complete_provider_callback(
    provider: str,
    code: Annotated[str, Query(min_length=1)],
    state: Annotated[str, Query(min_length=1)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    http_client: Annotated[httpx.AsyncClient | None, Depends(get_external_http_client)],
) -> OAuthCallbackResponse:
    """Complete Google OAuth callback, encrypting tokens in backend TokenVault (SEC-05)."""
    if provider != "google":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"OAuth callback is not supported for provider '{provider}'.",
        )
    try:
        conn = await exchange_google_code(
            session,
            code=code,
            state_token=state,
            http_client=http_client,
        )
    except ProviderIntegrationError as exc:
        code_status = (
            status.HTTP_503_SERVICE_UNAVAILABLE
            if exc.error_category == "unconfigured"
            else status.HTTP_400_BAD_REQUEST
        )
        raise HTTPException(status_code=code_status, detail=str(exc)) from exc

    await record_audit_event(
        session,
        actor="user",
        action_type="integration.connect",
        result="success",
        user_id=conn.user_id,
        provider="google",
        metadata={"scopes": list(conn.granted_scopes)},
    )
    return OAuthCallbackResponse(
        provider=conn.provider,
        health_status=conn.health_status,
        granted_scopes=list(conn.granted_scopes),
    )


@router.delete("/{provider}/connect", status_code=status.HTTP_204_NO_CONTENT)
async def disconnect_provider(
    provider: str,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> None:
    """Disconnect a provider and remove its encrypted credentials for this user (SEC-06)."""
    stmt = select(IntegrationConnection).where(
        IntegrationConnection.user_id == current_user.id,
        IntegrationConnection.provider == provider,
    )
    conn = (await session.execute(stmt)).scalar_one_or_none()
    if conn is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No connected '{provider}' integration found.",
        )
    await session.delete(conn)
    await record_audit_event(
        session,
        actor="user",
        action_type="integration.disconnect",
        result="success",
        user_id=current_user.id,
        provider=provider,
    )


@router.post(
    "/whatsapp/link",
    response_model=WhatsAppLinkResponse,
    status_code=status.HTTP_201_CREATED,
)
async def link_whatsapp_number(
    payload: WhatsAppLinkRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> WhatsAppLinkResponse:
    """Link an E.164 WhatsApp phone number to the authenticated user (OD-03, SEC-03)."""
    normalized = normalize_phone_number(payload.wa_phone_number)
    if len(normalized) < 8:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid WhatsApp phone number format.",
        )

    existing_stmt = select(WhatsAppLink).where(WhatsAppLink.wa_phone_number == normalized)
    existing = (await session.execute(existing_stmt)).scalar_one_or_none()
    if existing is not None:
        if existing.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This WhatsApp number is already linked to another account.",
            )
        existing.display_name = payload.display_name
        await session.flush()
        return WhatsAppLinkResponse.model_validate(existing)

    link = WhatsAppLink(
        user_id=current_user.id,
        wa_phone_number=normalized,
        display_name=payload.display_name,
        is_verified=True,
    )
    session.add(link)
    await session.flush()
    await record_audit_event(
        session,
        actor="user",
        action_type="integration.whatsapp_link",
        result="success",
        user_id=current_user.id,
        provider="whatsapp",
    )
    return WhatsAppLinkResponse.model_validate(link)
