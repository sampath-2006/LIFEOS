"""Security tests proving strict tenant isolation and credential protection (AC #1, AC #8)."""

from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authz import (
    AgentDisabledError,
    AuthorizationError,
    fetch_user_owned,
    load_integration_tokens,
    require_agent_enabled,
    store_integration_tokens,
)
from app.core.memory import SharedMemoryService
from app.core.security import TokenVaultError
from app.models.audit import AuditLog
from app.models.integration import IntegrationConnection
from app.models.shared_memory import SharedMemoryItem
from app.models.user import AgentState


async def _register_user(client: AsyncClient, email: str) -> tuple[UUID, str]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "TenantTestPassword!1",
            "full_name": email.split("@")[0],
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    return UUID(body["user"]["id"]), body["tokens"]["access_token"]


async def test_user_b_cannot_access_user_a_data_or_credentials(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Prove User A's tokens, shared memory, and exports remain isolated from User B."""
    user_a_id, _ = await _register_user(client, "usera@example.com")
    user_b_id, token_b = await _register_user(client, "userb@example.com")

    # User A stores encrypted Google OAuth credentials
    conn_a = await store_integration_tokens(
        db_session,
        user_id=user_a_id,
        provider="google",
        raw_token_payload='{"access_token":"ya29.a-secret","refresh_token":"1//a-refresh"}',
        granted_scopes=["https://www.googleapis.com/auth/calendar.readonly"],
        selected_calendars=["primary", "work@example.com"],
    )
    assert "ya29.a-secret" not in conn_a.encrypted_tokens
    assert "1//a-refresh" not in conn_a.encrypted_tokens

    # User A writes shared memory restricted to personal_assistant, and one for financial_assistant
    mem_pa = await SharedMemoryService.write_item(
        db_session,
        user_id=user_a_id,
        category="preferences",
        content={"morning_briefing": "08:00"},
        provenance="user",
        allowed_agents=["personal_assistant"],
    )
    await SharedMemoryService.write_item(
        db_session,
        user_id=user_a_id,
        category="tax_notes",
        content={"deduction": 1200},
        provenance="user",
        allowed_agents=["financial_assistant"],
    )
    await db_session.commit()

    # 1. User B cannot fetch User A's integration connection or shared memory by ID
    assert (
        await fetch_user_owned(
            db_session, IntegrationConnection, record_id=conn_a.id, user_id=user_b_id
        )
        is None
    )
    assert (
        await fetch_user_owned(db_session, SharedMemoryItem, record_id=mem_pa.id, user_id=user_b_id)
        is None
    )

    # 2. User B cannot load User A's decrypted OAuth tokens
    with pytest.raises(AuthorizationError):
        await load_integration_tokens(db_session, user_id=user_b_id, provider="google")

    # 3. Even if User A's encrypted envelope were copied into User B's row, AAD blocks decryption
    from app.core.authz import get_token_vault

    with pytest.raises(TokenVaultError):
        get_token_vault().decrypt(conn_a.encrypted_tokens, user_id=user_b_id, provider="google")

    # 4. User B cannot read or delete User A's shared memory items
    assert (
        await SharedMemoryService.read_items(
            db_session, user_id=user_b_id, agent_key="personal_assistant"
        )
        == []
    )
    assert (
        await SharedMemoryService.delete_item(db_session, user_id=user_b_id, item_id=mem_pa.id)
        is False
    )

    # 5. Agent-level permission check prevents Personal Assistant from reading Financial memory
    pa_items = await SharedMemoryService.read_items(
        db_session, user_id=user_a_id, agent_key="personal_assistant"
    )
    assert len(pa_items) == 1
    assert pa_items[0].category == "preferences"

    # 6. User B's API export contains only User B's empty integrations/memory, never User A's
    export_b = await client.get(
        "/api/v1/auth/export", headers={"Authorization": f"Bearer {token_b}"}
    )
    assert export_b.status_code == 200
    export_json = export_b.json()
    assert export_json["user"]["email"] == "userb@example.com"
    assert export_json["integrations"] == []
    assert export_json["shared_memory"] == []


async def test_agent_disabled_guard_blocks_work(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Verify FR-PA-20 agent enable/disable guard rejects work when agent is disabled."""
    user_id, _ = await _register_user(client, "toggle@example.com")
    state = await require_agent_enabled(db_session, user_id=user_id, agent_key="personal_assistant")
    assert state.is_enabled is True

    stmt = select(AgentState).where(
        AgentState.user_id == user_id, AgentState.agent_key == "personal_assistant"
    )
    row = (await db_session.execute(stmt)).scalar_one()
    row.is_enabled = False
    await db_session.commit()

    with pytest.raises(AgentDisabledError):
        await require_agent_enabled(db_session, user_id=user_id, agent_key="personal_assistant")


async def test_audit_logs_exist_and_exclude_secrets(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Verify failed auth audit events are recorded without storing plaintext secrets."""
    await client.post(
        "/api/v1/auth/login",
        json={"email": "missing@example.com", "password": "SuperSecretPassword99"},
    )
    logs = list((await db_session.execute(select(AuditLog))).scalars().all())
    assert len(logs) >= 1
    serialized = str([log.metadata_redacted for log in logs])
    assert "SuperSecretPassword99" not in serialized
