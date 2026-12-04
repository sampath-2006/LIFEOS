"""Phase 4 reliability, provider outage, rate-limit, expiry, and idempotency tests (NFR-03)."""

import json
from datetime import UTC, datetime, timedelta
from uuid import UUID

import httpx
import pytest
import respx
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.personal_assistant.graph import resolve_pending_confirmation
from app.agents.personal_assistant.state import IntentExtractionResult
from app.api.v1.agents import get_agent_llm_provider, get_external_http_client
from app.config import get_settings
from app.core.authz import store_integration_tokens
from app.integrations.base import ProviderIntegrationError
from app.integrations.booking.sandbox_partner import SandboxBookingAdapter
from app.integrations.google_calendar import GoogleCalendarAdapter
from app.integrations.google_maps import GoogleMapsPlacesAdapter
from app.llm.base import (
    BaseLLMProvider,
    LLMMessage,
    LLMResponse,
    LLMUsage,
    ProviderCapabilities,
)
from app.models.agent import PendingConfirmation
from app.models.integration import IntegrationConnection


class _StaticLLM(BaseLLMProvider):
    provider_name = "groq"
    model_id = "openai/gpt-oss-20b"
    capabilities = ProviderCapabilities(131_072, True, True, True)

    def __init__(self, result: IntentExtractionResult) -> None:
        self._result = result

    async def chat_complete(
        self, messages: object, *, temperature: float | None = None, max_tokens: int | None = None
    ) -> LLMResponse:
        return LLMResponse("ok", "groq", self.model_id, LLMUsage(1, 1, 5))

    async def structured_output(  # type: ignore[override]
        self,
        messages: list[LLMMessage],
        schema: type[IntentExtractionResult],
        *,
        temperature: float | None = None,
    ) -> tuple[IntentExtractionResult, LLMResponse]:
        return self._result, LLMResponse("{}", "groq", self.model_id, LLMUsage(10, 5, 10))


async def _register(client: AsyncClient, email: str) -> tuple[UUID, str]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "RelPassword!1", "full_name": "Reliability User"},
    )
    assert resp.status_code == 201
    return UUID(resp.json()["user"]["id"]), resp.json()["tokens"]["access_token"]


async def test_provider_outages_and_rate_limits_degrade_gracefully(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify 429/503/network errors degrade safely without leaking tokens (FR-PA-22, §10)."""
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "test-maps-key")
    get_settings.cache_clear()

    user_id, _ = await _register(client, "outage@example.com")
    await store_integration_tokens(
        db_session,
        user_id=user_id,
        provider="google",
        raw_token_payload=json.dumps(
            {
                "access_token": "ya29.secret-should-not-leak",
                "refresh_token": "1//secret-refresh",
                "expires_at": (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
            }
        ),
        granted_scopes=["https://www.googleapis.com/auth/calendar"],
    )
    await db_session.commit()

    with respx.mock(assert_all_called=False) as mock_router:
        mock_router.get("https://www.googleapis.com/calendar/v3/users/me/calendarList").mock(
            return_value=httpx.Response(429, json={"error": "rateLimitExceeded"})
        )
        mock_router.post("https://places.googleapis.com/v1/places:searchText").mock(
            side_effect=httpx.ConnectError("upstream unreachable")
        )

        async with httpx.AsyncClient() as ext_client:
            cal = GoogleCalendarAdapter(db_session, user_id=user_id, http_client=ext_client)
            with pytest.raises(ProviderIntegrationError) as cal_exc:
                await cal.list_calendars()
            assert cal_exc.value.error_category == "rate_limit"

            conn = (
                await db_session.execute(
                    select(IntegrationConnection).where(
                        IntegrationConnection.user_id == user_id,
                        IntegrationConnection.provider == "google",
                    )
                )
            ).scalar_one()
            assert conn.health_status == "degraded"
            assert conn.last_http_status == 429
            assert "ya29.secret" not in (conn.last_error or "")

            maps = GoogleMapsPlacesAdapter(http_client=ext_client)
            with pytest.raises(ProviderIntegrationError) as maps_exc:
                await maps.search_places(query="clinic")
            assert maps_exc.value.error_category == "provider_unavailable"
    get_settings.cache_clear()


async def test_booking_idempotency_and_confirmation_expiry(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Verify duplicate booking retries reuse one record and expired confirmations fail safely."""
    user_id, token = await _register(client, "idem_book@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    app = client._transport.app  # type: ignore[attr-defined]

    adapter = SandboxBookingAdapter(db_session, user_id=user_id)
    scheduled = datetime.now(UTC) + timedelta(days=2)
    b1, out1 = await adapter.create_booking(
        venue_name="Downtown Clinic",
        venue_place_id="p-1",
        scheduled_at=scheduled,
        party_size=1,
        idempotency_key="retry-book-key-111",
    )
    b2, out2 = await adapter.create_booking(
        venue_name="Downtown Clinic",
        venue_place_id="p-1",
        scheduled_at=scheduled,
        party_size=1,
        idempotency_key="retry-book-key-111",
    )
    assert b1.id == b2.id
    assert out1.confirmation_ref == out2.confirmation_ref

    # Create a confirmation and expire it before approval
    app.dependency_overrides[get_agent_llm_provider] = lambda: _StaticLLM(
        IntentExtractionResult(
            intent="book_appointment",
            venue_name="Downtown Clinic",
            scheduled_at_iso=scheduled.isoformat(),
        )
    )
    try:
        req = await client.post(
            "/api/v1/agents/personal-assistant/messages",
            json={"message": "Book Downtown Clinic"},
            headers=headers,
        )
        conf_id = UUID(req.json()["confirmation"]["id"])
        row = await db_session.get(PendingConfirmation, conf_id)
        assert row is not None
        row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        await db_session.commit()

        res = await resolve_pending_confirmation(
            db_session,
            user_id=user_id,
            confirmation_id=conf_id,
            decision="approve",
        )
        assert res is not None
        assert res.status == "expired"
        assert "expired" in res.reply.lower()
    finally:
        app.dependency_overrides.pop(get_agent_llm_provider, None)
        app.dependency_overrides.pop(get_external_http_client, None)
