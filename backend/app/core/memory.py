"""Permission-gated user-scoped shared memory service (FR-PA-19, SRS §5.2)."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authz import AuthorizationError, fetch_user_owned
from app.models.shared_memory import SharedMemoryItem

VALID_PROVENANCES = frozenset({"user", "external_provider", "agent_inference", "system_generated"})
VALID_AGENT_KEYS = frozenset(
    {
        "personal_assistant",
        "professional_assistant",
        "career_assistant",
        "financial_assistant",
        "global_intelligence_assistant",
    }
)


class SharedMemoryService:
    """Enforces tenant scoping, provenance, and agent-level permissions on shared memory."""

    @staticmethod
    async def write_item(
        session: AsyncSession,
        *,
        user_id: UUID,
        category: str,
        content: dict[str, Any],
        provenance: str,
        allowed_agents: list[str],
        expires_at: datetime | None = None,
    ) -> SharedMemoryItem:
        """Create a user-scoped shared memory record with validated provenance and ACL."""
        if provenance not in VALID_PROVENANCES:
            raise AuthorizationError(f"Unsupported provenance '{provenance}'.")
        unknown_agents = set(allowed_agents) - VALID_AGENT_KEYS
        if unknown_agents:
            raise AuthorizationError(f"Unknown agent keys: {sorted(unknown_agents)}")

        item = SharedMemoryItem(
            user_id=user_id,
            category=category,
            content=content,
            provenance=provenance,
            allowed_agents=sorted(set(allowed_agents)),
            expires_at=expires_at,
        )
        session.add(item)
        await session.flush()
        return item

    @staticmethod
    async def read_items(
        session: AsyncSession,
        *,
        user_id: UUID,
        agent_key: str,
        category: str | None = None,
    ) -> list[SharedMemoryItem]:
        """Return non-expired user-owned memory items explicitly permitted for ``agent_key``."""
        if agent_key not in VALID_AGENT_KEYS:
            raise AuthorizationError(f"Unknown agent key '{agent_key}'.")

        now = datetime.now(UTC)
        stmt = select(SharedMemoryItem).where(
            SharedMemoryItem.user_id == user_id,
            or_(SharedMemoryItem.expires_at.is_(None), SharedMemoryItem.expires_at > now),
        )
        if category is not None:
            stmt = stmt.where(SharedMemoryItem.category == category)

        rows = (await session.execute(stmt)).scalars().all()
        return [item for item in rows if agent_key in item.allowed_agents]

    @staticmethod
    async def delete_item(
        session: AsyncSession,
        *,
        user_id: UUID,
        item_id: UUID,
    ) -> bool:
        """Delete a shared memory item only if owned by ``user_id``."""
        item = await fetch_user_owned(session, SharedMemoryItem, record_id=item_id, user_id=user_id)
        if item is None:
            return False
        await session.delete(item)
        await session.flush()
        return True
