"""Meta WhatsApp Cloud API adapter with HMAC webhook verification (OD-03, SEC-01)."""

import hashlib
import hmac
from dataclasses import dataclass
from typing import Any

import httpx

from app.config import get_settings
from app.integrations.base import ProviderIntegrationError

WHATSAPP_GRAPH_BASE = "https://graph.facebook.com/v21.0"


@dataclass(frozen=True)
class InboundWhatsAppMessage:
    """Parsed inbound WhatsApp user message."""

    wa_phone_number: str
    message_id: str
    text: str


def normalize_phone_number(raw_phone: str) -> str:
    """Normalize E.164-like phone numbers to digits with leading '+'."""
    digits = "".join(ch for ch in raw_phone if ch.isdigit())
    return f"+{digits}" if digits else ""


def verify_whatsapp_signature(*, raw_body: bytes, signature_header: str | None) -> bool:
    """Verify Meta ``X-Hub-Signature-256`` HMAC-SHA256 webhook signature (SEC-01)."""
    settings = get_settings()
    if not settings.whatsapp_app_secret or not signature_header:
        return False
    expected_hex = hmac.new(
        settings.whatsapp_app_secret.get_secret_value().encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    expected_header = f"sha256={expected_hex}"
    return hmac.compare_digest(expected_header, signature_header.strip())


def extract_inbound_whatsapp_messages(payload: dict[str, Any]) -> list[InboundWhatsAppMessage]:
    """Extract normalized inbound text messages from a WhatsApp Cloud webhook payload."""
    inbound: list[InboundWhatsAppMessage] = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for msg in value.get("messages", []):
                if msg.get("type") != "text":
                    continue
                body = msg.get("text", {}).get("body")
                sender = normalize_phone_number(str(msg.get("from", "")))
                if sender and body:
                    inbound.append(
                        InboundWhatsAppMessage(
                            wa_phone_number=sender,
                            message_id=str(msg.get("id") or ""),
                            text=str(body),
                        )
                    )
    return inbound


class WhatsAppCloudAdapter:
    """Async Meta WhatsApp Cloud API outbound messaging client."""

    def __init__(self, *, http_client: httpx.AsyncClient | None = None) -> None:
        self._http_client = http_client

    async def send_text_message(self, *, to_phone: str, text: str) -> str:
        """Send a text message to a verified WhatsApp recipient."""
        settings = get_settings()
        if not settings.whatsapp_access_token or not settings.whatsapp_phone_number_id:
            raise ProviderIntegrationError(
                "WhatsApp Cloud API credentials are not configured on the backend.",
                error_category="unconfigured",
            )

        url = f"{WHATSAPP_GRAPH_BASE}/{settings.whatsapp_phone_number_id}/messages"
        headers = {
            "Authorization": f"Bearer {settings.whatsapp_access_token.get_secret_value()}",
            "Content-Type": "application/json",
        }
        payload = {
            "messaging_product": "whatsapp",
            "to": to_phone.lstrip("+"),
            "type": "text",
            "text": {"body": text[:4096]},
        }

        async def _post(client: httpx.AsyncClient) -> httpx.Response:
            return await client.post(url, headers=headers, json=payload)

        try:
            if self._http_client is not None:
                resp = await _post(self._http_client)
            else:
                async with httpx.AsyncClient(
                    timeout=settings.external_http_timeout_seconds
                ) as client:
                    resp = await _post(client)
        except httpx.HTTPError as exc:
            raise ProviderIntegrationError(
                "WhatsApp Cloud API network error.",
                error_category="provider_unavailable",
            ) from exc

        if resp.status_code >= 400:
            raise ProviderIntegrationError(
                f"WhatsApp Cloud API error (HTTP {resp.status_code}).",
                error_category="provider_unavailable",
                status_code=resp.status_code,
            )

        messages = resp.json().get("messages", [])
        return str(messages[0].get("id")) if messages else ""
