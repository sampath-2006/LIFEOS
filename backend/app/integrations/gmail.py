"""Gmail API adapter for search, read, drafts, and confirmed sends (FR-PA-10..12)."""

import base64
import time
from email.message import EmailMessage
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.personal_assistant.policies import wrap_untrusted_content
from app.config import get_settings
from app.integrations.base import EmailDraftData, EmailMessageSummary, ProviderIntegrationError
from app.integrations.google_oauth import get_valid_google_access_token
from app.integrations.registry import IntegrationRegistry

GMAIL_API_BASE = "https://gmail.googleapis.com/gmail/v1"


def _encode_rfc2822(*, recipient: str, subject: str, body: str) -> str:
    msg = EmailMessage()
    msg["To"] = recipient
    msg["Subject"] = subject
    msg.set_content(body)
    return base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")


def _header_value(headers: list[dict[str, Any]], name: str) -> str:
    name_lower = name.lower()
    for item in headers:
        if str(item.get("name", "")).lower() == name_lower:
            return str(item.get("value", ""))
    return ""


class GmailAdapter:
    """Async Gmail REST v1 adapter scoped to the authenticated user."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        user_id: UUID,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._session = session
        self._user_id = user_id
        self._http_client = http_client

    async def _request(
        self,
        method: str,
        path: str,
        *,
        operation: str,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        token = await get_valid_google_access_token(
            self._session, user_id=self._user_id, http_client=self._http_client
        )
        headers = {"Authorization": f"Bearer {token}"}
        url = f"{GMAIL_API_BASE}{path}"
        started = time.perf_counter()

        async def _send(client: httpx.AsyncClient) -> httpx.Response:
            return await client.request(method, url, headers=headers, params=params, json=json_body)

        try:
            if self._http_client is not None:
                resp = await _send(self._http_client)
            else:
                timeout = get_settings().external_http_timeout_seconds
                async with httpx.AsyncClient(timeout=timeout) as client:
                    resp = await _send(client)
        except httpx.HTTPError as exc:
            latency_ms = max(1, int((time.perf_counter() - started) * 1000))
            await IntegrationRegistry.record_operation(
                self._session,
                user_id=self._user_id,
                provider="google",
                operation=operation,
                http_method=method,
                http_status=None,
                latency_ms=latency_ms,
                success=False,
                error_message=type(exc).__name__,
            )
            raise ProviderIntegrationError(
                "Gmail network error.", error_category="provider_unavailable"
            ) from exc

        latency_ms = max(1, int((time.perf_counter() - started) * 1000))
        if resp.status_code in {401, 403}:
            await IntegrationRegistry.record_operation(
                self._session,
                user_id=self._user_id,
                provider="google",
                operation=operation,
                http_method=method,
                http_status=resp.status_code,
                latency_ms=latency_ms,
                success=False,
                error_message="authorization_failed",
                health_status="reconnect_required",
            )
            raise ProviderIntegrationError(
                "Gmail authorization expired or missing required scope. Please reconnect Google.",
                error_category="auth_revoked",
                status_code=resp.status_code,
            )

        if resp.status_code >= 400:
            await IntegrationRegistry.record_operation(
                self._session,
                user_id=self._user_id,
                provider="google",
                operation=operation,
                http_method=method,
                http_status=resp.status_code,
                latency_ms=latency_ms,
                success=False,
                error_message=f"http_{resp.status_code}",
            )
            raise ProviderIntegrationError(
                f"Gmail API error (HTTP {resp.status_code}).",
                error_category="rate_limit" if resp.status_code == 429 else "provider_unavailable",
                status_code=resp.status_code,
            )

        await IntegrationRegistry.record_operation(
            self._session,
            user_id=self._user_id,
            provider="google",
            operation=operation,
            http_method=method,
            http_status=resp.status_code,
            latency_ms=latency_ms,
            success=True,
        )
        return dict(resp.json()) if resp.content else {}

    async def search_messages(
        self, *, query: str, max_results: int = 5
    ) -> list[EmailMessageSummary]:
        """Search Gmail messages and wrap external content in untrusted delimiters (§6.4)."""
        list_data = await self._request(
            "GET",
            "/users/me/messages",
            operation="gmail.messages.list",
            params={"q": query, "maxResults": max_results},
        )
        summaries: list[EmailMessageSummary] = []
        for item in list_data.get("messages", [])[:max_results]:
            msg_id = str(item["id"])
            detail = await self._request(
                "GET",
                f"/users/me/messages/{msg_id}",
                operation="gmail.messages.get",
                params={"format": "metadata", "metadataHeaders": ["From", "Subject", "Date"]},
            )
            headers = detail.get("payload", {}).get("headers", [])
            snippet = str(detail.get("snippet") or "")
            summaries.append(
                EmailMessageSummary(
                    message_id=msg_id,
                    thread_id=str(detail.get("threadId") or msg_id),
                    sender=_header_value(headers, "From") or "unknown",
                    subject=_header_value(headers, "Subject") or "(No subject)",
                    snippet_untrusted=wrap_untrusted_content("gmail_snippet", snippet),
                    received_at=_header_value(headers, "Date") or None,
                )
            )
        return summaries

    async def create_draft(self, *, recipient: str, subject: str, body: str) -> EmailDraftData:
        """Create an email draft for user review (FR-PA-11)."""
        raw = _encode_rfc2822(recipient=recipient, subject=subject, body=body)
        resp = await self._request(
            "POST",
            "/users/me/drafts",
            operation="gmail.drafts.create",
            json_body={"message": {"raw": raw}},
        )
        return EmailDraftData(
            draft_id=str(resp.get("id") or ""),
            recipient=recipient,
            subject=subject,
        )

    async def send_message(self, *, recipient: str, subject: str, body: str) -> str:
        """Send an email after explicit confirmation gate approval (FR-PA-12, SEC-07)."""
        raw = _encode_rfc2822(recipient=recipient, subject=subject, body=body)
        resp = await self._request(
            "POST",
            "/users/me/messages/send",
            operation="gmail.messages.send",
            json_body={"raw": raw},
        )
        return str(resp.get("id") or "")
