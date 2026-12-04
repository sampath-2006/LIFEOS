"""Integration tests for Tasks, Reminders, quiet hours, ARQ delivery logic, and retention."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.jobs import process_reminder_delivery, purge_expired_retention_data
from app.integrations.fcm import PushNotificationResult
from app.models.agent import ChatMessage
from app.models.audit import AuditLog
from app.models.user import AgentState, User


class _FakeDispatcher:
    def __init__(self) -> None:
        self.sent_calls: list[tuple[list[str], str, str]] = []

    async def send_to_tokens(
        self,
        tokens: list[str],
        *,
        title: str,
        body: str,
        data: dict[str, str] | None = None,
    ) -> PushNotificationResult:
        self.sent_calls.append((tokens, title, body))
        return PushNotificationResult(
            delivered_count=len(tokens), failed_count=0, outcome="delivered"
        )


async def _register(client: AsyncClient, email: str) -> tuple[UUID, str]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Phase2Password!1", "full_name": "Tester"},
    )
    assert resp.status_code == 201
    return UUID(resp.json()["user"]["id"]), resp.json()["tokens"]["access_token"]


async def test_tasks_crud_subtasks_and_tenant_isolation(client: AsyncClient) -> None:
    """Verify FR-PA-07, FR-PA-08 task lifecycle and strict cross-user isolation."""
    _, token_a = await _register(client, "taska@example.com")
    _, token_b = await _register(client, "taskb@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    create_resp = await client.post(
        "/api/v1/tasks",
        json={"title": "Prepare tax docs", "priority": "high", "category": "finance"},
        headers=headers_a,
    )
    assert create_resp.status_code == 201
    task_id = create_resp.json()["id"]
    assert create_resp.json()["status"] == "todo"

    sub_resp = await client.post(
        "/api/v1/tasks",
        json={"title": "Download W2", "parent_task_id": task_id},
        headers=headers_a,
    )
    assert sub_resp.status_code == 201
    assert sub_resp.json()["parent_task_id"] == task_id

    # Complete and reopen transitions completed_at
    done_resp = await client.patch(
        f"/api/v1/tasks/{task_id}", json={"status": "done"}, headers=headers_a
    )
    assert done_resp.status_code == 200
    assert done_resp.json()["completed_at"] is not None

    reopen_resp = await client.patch(
        f"/api/v1/tasks/{task_id}", json={"status": "todo"}, headers=headers_a
    )
    assert reopen_resp.status_code == 200
    assert reopen_resp.json()["completed_at"] is None

    # User B cannot read, patch, or delete User A's task
    list_b = await client.get("/api/v1/tasks", headers=headers_b)
    assert list_b.status_code == 200
    assert list_b.json() == []
    assert (
        await client.patch(
            f"/api/v1/tasks/{task_id}", json={"title": "Hijacked"}, headers=headers_b
        )
    ).status_code == 404
    assert (await client.delete(f"/api/v1/tasks/{task_id}", headers=headers_b)).status_code == 404


async def test_reminders_idempotency_quiet_hours_and_fcm_delivery(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Verify FR-PA-09, FR-PA-18, OD-08 quiet hours, and idempotent delivery."""
    user_id, token = await _register(client, "rem@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Register FCM device token
    dev_resp = await client.post(
        "/api/v1/notifications/devices",
        json={"fcm_token": "fcm-token-android-pixel-9-123456", "device_name": "Pixel 9"},
        headers=headers,
    )
    assert dev_resp.status_code == 201

    # Configure quiet hours 22:00 -> 07:00 UTC
    user = await db_session.get(User, user_id)
    assert user is not None
    user.quiet_hours_start = "22:00"
    user.quiet_hours_end = "07:00"
    user.quiet_hours_urgent_bypass = True
    await db_session.commit()

    scheduled = (datetime.now(UTC) + timedelta(minutes=5)).isoformat()
    # Idempotent reminder creation
    r1 = await client.post(
        "/api/v1/reminders",
        json={
            "title": "Water plants",
            "scheduled_at": scheduled,
            "channel": "fcm",
            "is_urgent": False,
            "idempotency_key": "idem-water-plants-1",
        },
        headers=headers,
    )
    r2 = await client.post(
        "/api/v1/reminders",
        json={
            "title": "Water plants",
            "scheduled_at": scheduled,
            "channel": "fcm",
            "is_urgent": False,
            "idempotency_key": "idem-water-plants-1",
        },
        headers=headers,
    )
    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r1.json()["id"] == r2.json()["id"]
    non_urgent_id = UUID(r1.json()["id"])

    # Non-urgent reminder during quiet hours (23:30 UTC) is deferred
    dispatcher = _FakeDispatcher()
    outcome_quiet = await process_reminder_delivery(
        db_session,
        reminder_id=non_urgent_id,
        user_id=user_id,
        dispatcher=dispatcher,
        now_utc=datetime(2026, 12, 4, 23, 30, tzinfo=UTC),
    )
    assert outcome_quiet == "deferred_quiet_hours"
    assert dispatcher.sent_calls == []

    # Urgent reminder bypasses quiet hours and delivers via FCM once
    urgent_resp = await client.post(
        "/api/v1/reminders",
        json={
            "title": "Flight check-in",
            "scheduled_at": scheduled,
            "channel": "fcm",
            "is_urgent": True,
        },
        headers=headers,
    )
    urgent_id = UUID(urgent_resp.json()["id"])
    outcome_urgent = await process_reminder_delivery(
        db_session,
        reminder_id=urgent_id,
        user_id=user_id,
        dispatcher=dispatcher,
        now_utc=datetime(2026, 12, 4, 23, 30, tzinfo=UTC),
    )
    assert outcome_urgent == "sent"
    assert len(dispatcher.sent_calls) == 1

    # Retrying delivery on an already-sent reminder is idempotent (no duplicate push)
    retry_outcome = await process_reminder_delivery(
        db_session,
        reminder_id=urgent_id,
        user_id=user_id,
        dispatcher=dispatcher,
        now_utc=datetime(2026, 12, 4, 23, 31, tzinfo=UTC),
    )
    assert retry_outcome == "skipped_status_sent"
    assert len(dispatcher.sent_calls) == 1

    # Disabling Agent 1 skips pending reminder delivery (FR-PA-20)
    pending_resp = await client.post(
        "/api/v1/reminders",
        json={"title": "Evening walk", "scheduled_at": scheduled, "channel": "fcm"},
        headers=headers,
    )
    pending_id = UUID(pending_resp.json()["id"])
    from sqlalchemy import select

    state = (
        await db_session.execute(
            select(AgentState).where(
                AgentState.user_id == user_id, AgentState.agent_key == "personal_assistant"
            )
        )
    ).scalar_one()
    state.is_enabled = False
    await db_session.commit()

    disabled_outcome = await process_reminder_delivery(
        db_session,
        reminder_id=pending_id,
        user_id=user_id,
        dispatcher=dispatcher,
        now_utc=datetime(2026, 12, 4, 14, 0, tzinfo=UTC),
    )
    assert disabled_outcome == "skipped_agent_disabled"


async def test_retention_purge_deletes_records_older_than_90_days(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Verify OD-09 90-day retention purge removes stale logs/chat and preserves recent ones."""
    user_id, _ = await _register(client, "retain@example.com")
    now = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)
    old_ts = now - timedelta(days=95)
    recent_ts = now - timedelta(days=5)

    db_session.add_all(
        [
            ChatMessage(
                user_id=user_id,
                thread_id="t1",
                role="user",
                content="old",
                created_at=old_ts,
            ),
            ChatMessage(
                user_id=user_id,
                thread_id="t1",
                role="user",
                content="recent",
                created_at=recent_ts,
            ),
            AuditLog(
                correlation_id="old-corr",
                user_id=user_id,
                actor="user",
                action_type="test.old",
                result="success",
                metadata_redacted={},
                created_at=old_ts,
            ),
        ]
    )
    await db_session.commit()

    purged = await purge_expired_retention_data(db_session, retention_days=90, now_utc=now)
    assert purged["chat_messages"] == 1
    assert purged["audit_logs"] >= 1
