"""Durable ARQ background jobs for reminder delivery, quiet hours, and 90-day retention."""

from datetime import UTC, datetime, timedelta
from typing import Any, ClassVar, cast
from uuid import UUID

import structlog
from arq.connections import ArqRedis, RedisSettings, create_pool
from arq.cron import cron
from sqlalchemy import CursorResult, delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.audit import record_audit_event
from app.core.authz import AgentDisabledError, fetch_user_owned, require_agent_enabled
from app.core.database import get_session_factory
from app.core.tasks_service import is_within_quiet_hours
from app.integrations.fcm import FCMNotificationDispatcher, NotificationDispatcher
from app.models.agent import ChatMessage
from app.models.audit import AuditLog, LLMTelemetry
from app.models.task import DeviceToken, Reminder
from app.models.user import User

logger = structlog.get_logger(__name__)


async def enqueue_reminder_job(reminder_id: UUID, user_id: UUID, defer_until: datetime) -> bool:
    """Enqueue a scheduled reminder job in Redis/ARQ if Redis is available."""
    settings = get_settings()
    if settings.app_env == "test":
        return False
    try:
        redis_cfg = RedisSettings.from_dsn(settings.redis_url)
        redis_cfg.conn_timeout = 1
        redis_cfg.conn_retries = 0
        pool: ArqRedis = await create_pool(redis_cfg)
        try:
            await pool.enqueue_job(
                "dispatch_reminder_job",
                str(reminder_id),
                str(user_id),
                _defer_until=defer_until,
                _job_id=f"reminder:{reminder_id}",
            )
        finally:
            await pool.aclose()
        return True
    except Exception as exc:
        logger.warning(
            "arq_enqueue_skipped", reason=type(exc).__name__, reminder_id=str(reminder_id)
        )
        return False


async def process_reminder_delivery(
    session: AsyncSession,
    *,
    reminder_id: UUID,
    user_id: UUID,
    dispatcher: NotificationDispatcher | None = None,
    now_utc: datetime | None = None,
) -> str:
    """Execute idempotent reminder delivery respecting Agent 1 toggle and quiet hours."""
    try:
        await require_agent_enabled(session, user_id=user_id, agent_key="personal_assistant")
    except AgentDisabledError:
        return "skipped_agent_disabled"

    reminder = await fetch_user_owned(session, Reminder, record_id=reminder_id, user_id=user_id)
    if reminder is None:
        return "not_found"
    if reminder.status != "pending":
        return f"skipped_status_{reminder.status}"

    user = (await session.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if user is None or not user.is_active:
        return "user_inactive"

    current_time = now_utc or datetime.now(UTC)
    in_quiet, resume_at = is_within_quiet_hours(user, current_time)
    if in_quiet and not (reminder.is_urgent and user.quiet_hours_urgent_bypass):
        reminder.status = "deferred_quiet_hours"
        reminder.delivery_outcome = (
            f"deferred_until:{resume_at.isoformat()}" if resume_at else "deferred_quiet_hours"
        )
        await record_audit_event(
            session,
            actor="system",
            action_type="reminder.deferred_quiet_hours",
            result="deferred",
            user_id=user_id,
            resource_type="reminder",
            resource_id=str(reminder.id),
        )
        await session.flush()
        return "deferred_quiet_hours"

    if reminder.channel == "fcm":
        token_stmt = select(DeviceToken.fcm_token).where(
            DeviceToken.user_id == user_id,
            DeviceToken.is_active.is_(True),
        )
        tokens = list((await session.execute(token_stmt)).scalars().all())
        active_dispatcher = dispatcher or FCMNotificationDispatcher()
        push_result = await active_dispatcher.send_to_tokens(
            tokens,
            title="LIFEOS Reminder",
            body=reminder.title,
            data={"reminder_id": str(reminder.id)},
        )
        reminder.status = "sent" if push_result.delivered_count > 0 else "failed"
        reminder.delivery_outcome = push_result.outcome
    else:
        reminder.status = "sent"
        reminder.delivery_outcome = f"recorded_{reminder.channel}"

    await record_audit_event(
        session,
        actor="system",
        action_type="reminder.deliver",
        result=reminder.status,
        user_id=user_id,
        resource_type="reminder",
        resource_id=str(reminder.id),
        metadata={"channel": reminder.channel, "outcome": reminder.delivery_outcome},
    )
    await session.flush()
    return reminder.status


async def purge_expired_retention_data(
    session: AsyncSession,
    *,
    retention_days: int | None = None,
    now_utc: datetime | None = None,
) -> dict[str, int]:
    """Delete chat history, audit logs, and telemetry older than ``retention_days`` (OD-09)."""
    days = retention_days if retention_days is not None else get_settings().data_retention_days
    cutoff = (now_utc or datetime.now(UTC)) - timedelta(days=days)

    chat_res = cast(
        CursorResult[Any],
        await session.execute(delete(ChatMessage).where(ChatMessage.created_at < cutoff)),
    )
    audit_res = cast(
        CursorResult[Any],
        await session.execute(delete(AuditLog).where(AuditLog.created_at < cutoff)),
    )
    llm_res = cast(
        CursorResult[Any],
        await session.execute(delete(LLMTelemetry).where(LLMTelemetry.created_at < cutoff)),
    )
    await session.flush()
    return {
        "chat_messages": int(chat_res.rowcount or 0),
        "audit_logs": int(audit_res.rowcount or 0),
        "llm_telemetry": int(llm_res.rowcount or 0),
    }


async def dispatch_reminder_job(_ctx: dict[str, Any], reminder_id: str, user_id: str) -> str:
    """ARQ worker task entrypoint for reminder dispatch."""
    session_factory = get_session_factory()
    async with session_factory() as session:
        outcome = await process_reminder_delivery(
            session,
            reminder_id=UUID(reminder_id),
            user_id=UUID(user_id),
        )
        await session.commit()
        return outcome


async def purge_expired_retention_data_job(_ctx: dict[str, Any]) -> dict[str, int]:
    """ARQ daily cron entrypoint enforcing OD-09 90-day retention."""
    session_factory = get_session_factory()
    async with session_factory() as session:
        counts = await purge_expired_retention_data(session)
        await session.commit()
        return counts


class WorkerSettings:
    """ARQ worker configuration for background reminder & retention jobs."""

    functions: ClassVar[list[Any]] = [dispatch_reminder_job, purge_expired_retention_data_job]
    cron_jobs: ClassVar[list[Any]] = [
        cron(cast(Any, purge_expired_retention_data_job), hour=2, minute=0)
    ]
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
