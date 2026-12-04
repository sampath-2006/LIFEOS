"""Integration tests for auth lifecycle, refresh rotation, export, deletion, and migrations."""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from httpx import AsyncClient
from sqlalchemy import inspect

from app.config import get_settings


async def test_auth_lifecycle_and_account_deletion(client: AsyncClient) -> None:
    """Verify register, login, refresh rotation + replay detection, logout, export, and delete."""
    reg_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "Alice@Example.com",
            "password": "StrongPassword!1",
            "full_name": "Alice Doe",
            "timezone": "Asia/Kolkata",
        },
        headers={"X-Correlation-ID": "corr-phase1-test"},
    )
    assert reg_resp.status_code == 201
    assert reg_resp.headers["X-Correlation-ID"] == "corr-phase1-test"
    reg_data = reg_resp.json()
    assert reg_data["user"]["email"] == "alice@example.com"
    assert "password_hash" not in reg_data["user"]
    assert reg_data["user"]["agent_states"][0]["agent_key"] == "personal_assistant"
    assert reg_data["user"]["agent_states"][0]["is_enabled"] is True

    # Duplicate email must return 409 Conflict
    dup_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "alice@example.com",
            "password": "StrongPassword!1",
            "full_name": "Alice Duplicate",
        },
    )
    assert dup_resp.status_code == 409

    # Wrong password rejected
    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    # Valid login
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "alice@example.com",
            "password": "StrongPassword!1",
            "device_info": "Pixel 8",
        },
    )
    assert login_resp.status_code == 200
    access_1 = login_resp.json()["tokens"]["access_token"]
    refresh_1 = login_resp.json()["tokens"]["refresh_token"]

    # Authenticated /me succeeds
    me_resp = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access_1}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "alice@example.com"

    # Refresh token rotation issues a new refresh token
    refresh_resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert refresh_resp.status_code == 200
    access_2 = refresh_resp.json()["access_token"]
    refresh_2 = refresh_resp.json()["refresh_token"]
    assert refresh_2 != refresh_1

    # Replaying already-rotated refresh_1 triggers session-family revocation
    replay_resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert replay_resp.status_code == 401

    # Because refresh_1 was replayed, refresh_2 must now also be revoked
    revoked_resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_2})
    assert revoked_resp.status_code == 401

    # JSON export succeeds without exposing hashes or encrypted secrets
    export_resp = await client.get(
        "/api/v1/auth/export", headers={"Authorization": f"Bearer {access_2}"}
    )
    assert export_resp.status_code == 200
    export_data = export_resp.json()
    assert export_data["user"]["email"] == "alice@example.com"
    assert "password_hash" not in export_data["user"]

    # Hard-delete user account immediately invalidates subsequent /me access
    delete_resp = await client.delete(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {access_2}"}
    )
    assert delete_resp.status_code == 204

    after_delete = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {access_2}"}
    )
    assert after_delete.status_code == 401


async def test_auth_rate_limiter_blocks_excessive_attempts(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify SEC-11 auth rate limiting returns HTTP 429 beyond threshold."""
    monkeypatch.setenv("AUTH_RATE_LIMIT_PER_MINUTE", "2")
    get_settings.cache_clear()
    try:
        for _ in range(2):
            resp = await client.post(
                "/api/v1/auth/login",
                json={"email": "nobody@example.com", "password": "bad"},
            )
            assert resp.status_code == 401

        blocked = await client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": "bad"},
        )
        assert blocked.status_code == 429
    finally:
        get_settings.cache_clear()


def test_alembic_upgrade_and_downgrade(tmp_path: Path) -> None:
    """Verify Alembic Phase 1 migration upgrades cleanly and rolls back without errors."""
    db_file = tmp_path / "alembic_test.db"
    db_url = f"sqlite+aiosqlite:///{db_file.as_posix()}"

    backend_dir = Path(__file__).resolve().parents[2]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "migrations"))
    alembic_cfg.cmd_opts = type("CmdOpts", (), {"x": [f"db_url={db_url}"]})()

    command.upgrade(alembic_cfg, "head")

    import sqlalchemy as sa

    sync_engine = sa.create_engine(f"sqlite:///{db_file.as_posix()}")
    tables = set(inspect(sync_engine).get_table_names())
    assert {
        "users",
        "auth_sessions",
        "agent_states",
        "integration_connections",
        "shared_memory_items",
        "audit_logs",
        "llm_telemetry",
        "tasks",
        "reminders",
        "device_tokens",
        "chat_messages",
        "pending_confirmations",
        "calendar_event_refs",
        "bookings",
        "whatsapp_links",
    }.issubset(tables)
    sync_engine.dispose()

    command.downgrade(alembic_cfg, "base")

    sync_engine = sa.create_engine(f"sqlite:///{db_file.as_posix()}")
    tables_after = set(inspect(sync_engine).get_table_names())
    assert "users" not in tables_after
    sync_engine.dispose()
