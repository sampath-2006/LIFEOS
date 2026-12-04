"""Provider push/watch and WhatsApp Cloud API webhook receivers (SDD §6, OD-03)."""

import hmac
from datetime import UTC, datetime
from typing import Annotated, Any

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.personal_assistant.graph import run_personal_assistant_turn
from app.api.v1.agents import get_agent_llm_provider, get_external_http_client
from app.config import get_settings
from app.core.audit import record_audit_event
from app.core.database import get_db_session
from app.integrations.base import ProviderIntegrationError
from app.integrations.whatsapp import (
    WhatsAppCloudAdapter,
    extract_inbound_whatsapp_messages,
    verify_whatsapp_signature,
)
from app.llm.base import BaseLLMProvider
from app.models.calendar_booking import WhatsAppLink
from app.models.integration import IntegrationConnection

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.get("/whatsapp")
async def verify_whatsapp_webhook(
    hub_mode: Annotated[str, Query(alias="hub.mode")],
    hub_verify_token: Annotated[str, Query(alias="hub.verify_token")],
    hub_challenge: Annotated[str, Query(alias="hub.challenge")],
) -> Response:
    """Respond to Meta WhatsApp webhook subscription verification challenge."""
    settings = get_settings()
    expected = (
        settings.whatsapp_verify_token.get_secret_value()
        if settings.whatsapp_verify_token
        else None
    )
    if (
        hub_mode == "subscribe"
        and expected is not None
        and hmac.compare_digest(hub_verify_token, expected)
    ):
        return Response(content=hub_challenge, media_type="text/plain")
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid verify token.")


@router.post("/whatsapp")
async def receive_whatsapp_webhook(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    llm_provider: Annotated[BaseLLMProvider, Depends(get_agent_llm_provider)],
    http_client: Annotated[httpx.AsyncClient | None, Depends(get_external_http_client)],
    x_hub_signature_256: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    """Verify Meta signature, map sender phone -> LIFEOS user, and run Agent 1 (OD-03)."""
    raw_body = await request.body()
    if not verify_whatsapp_signature(raw_body=raw_body, signature_header=x_hub_signature_256):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid WhatsApp webhook signature.",
        )

    payload = await request.json()
    inbound_messages = extract_inbound_whatsapp_messages(payload)
    wa_client = WhatsAppCloudAdapter(http_client=http_client)
    processed = 0

    for msg in inbound_messages:
        link_stmt = select(WhatsAppLink).where(
            WhatsAppLink.wa_phone_number == msg.wa_phone_number,
            WhatsAppLink.is_verified.is_(True),
        )
        link = (await session.execute(link_stmt)).scalar_one_or_none()
        if link is None:
            continue

        result = await run_personal_assistant_turn(
            session,
            user_id=link.user_id,
            message=msg.text,
            thread_id=f"wa-{msg.wa_phone_number.lstrip('+')}",
            llm_provider=llm_provider,
            http_client=http_client,
        )
        reply_body = result.reply
        if result.confirmation is not None:
            reply_body += (
                f"\n[Open the LIFEOS Android app to approve or reject confirmation "
                f"{result.confirmation.id}]"
            )
        try:
            await wa_client.send_text_message(to_phone=msg.wa_phone_number, text=reply_body)
        except ProviderIntegrationError:
            pass
        processed += 1

    return {"status": "ok", "processed": processed}


@router.post("/{provider}", status_code=status.HTTP_202_ACCEPTED)
async def receive_provider_webhook(
    provider: str,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    x_goog_channel_id: Annotated[str | None, Header()] = None,
    x_goog_channel_token: Annotated[str | None, Header()] = None,
) -> dict[str, str]:
    """Receive Google Calendar/Gmail watch push notifications and verify channel token."""
    if provider != "google":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown webhook provider '{provider}'.",
        )

    settings = get_settings()
    expected_secret = (
        settings.google_webhook_channel_secret.get_secret_value()
        if settings.google_webhook_channel_secret
        else None
    )
    if expected_secret is not None:
        if not x_goog_channel_token or not hmac.compare_digest(
            x_goog_channel_token, expected_secret
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid Google channel token.",
            )

    if x_goog_channel_id:
        stmt = select(IntegrationConnection).where(
            IntegrationConnection.provider == "google",
            IntegrationConnection.watch_channel_id == x_goog_channel_id,
        )
        conn = (await session.execute(stmt)).scalar_one_or_none()
        if conn is not None:
            conn.last_sync_at = datetime.now(UTC)
            await record_audit_event(
                session,
                actor="provider_webhook",
                action_type="integration.webhook_received",
                result="success",
                user_id=conn.user_id,
                provider="google",
            )

    return {"status": "accepted"}
