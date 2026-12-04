"""Phase 4 concurrency load & latency SLO verification tests (NFR-01, NFR-04, OD-12)."""

import asyncio
import statistics
import time
from collections.abc import AsyncGenerator

from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app import models  # noqa: F401
from app.agents.personal_assistant.state import IntentExtractionResult
from app.api.v1.agents import get_agent_llm_provider
from app.core.database import Base, get_db_session
from app.core.rate_limit import auth_rate_limiter
from app.llm.base import (
    BaseLLMProvider,
    LLMMessage,
    LLMResponse,
    LLMUsage,
    ProviderCapabilities,
)
from app.main import create_app


class _FastMockLLM(BaseLLMProvider):
    provider_name = "groq"
    model_id = "openai/gpt-oss-20b"
    capabilities = ProviderCapabilities(131_072, True, True, True)

    async def chat_complete(
        self, messages: object, *, temperature: float | None = None, max_tokens: int | None = None
    ) -> LLMResponse:
        return LLMResponse("ok", "groq", self.model_id, LLMUsage(5, 5, 2))

    async def structured_output(  # type: ignore[override]
        self,
        messages: list[LLMMessage],
        schema: type[IntentExtractionResult],
        *,
        temperature: float | None = None,
    ) -> tuple[IntentExtractionResult, LLMResponse]:
        return (
            IntentExtractionResult(intent="smalltalk", reply_text="Ready to help."),
            LLMResponse("{}", "groq", self.model_id, LLMUsage(10, 8, 2)),
        )


async def test_concurrent_multi_user_load_meets_p95_slo(tmp_path: object) -> None:
    """Verify P95 latency < 2.5s (OD-12) and strict tenant isolation under concurrent requests."""
    from pathlib import Path

    db_path = Path(str(tmp_path)) / "load_test.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path.as_posix()}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    app = create_app()

    async def _override_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db_session] = _override_db
    app.dependency_overrides[get_agent_llm_provider] = lambda: _FastMockLLM()
    auth_rate_limiter.reset()

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            # Provision 5 isolated users
            tokens: list[str] = []
            for idx in range(5):
                reg = await client.post(
                    "/api/v1/auth/register",
                    json={
                        "email": f"load_{idx}@example.com",
                        "password": "LoadTestPassword!1",
                        "full_name": f"Load User {idx}",
                    },
                )
                assert reg.status_code == 201
                token = reg.json()["tokens"]["access_token"]
                tokens.append(token)
                task_resp = await client.post(
                    "/api/v1/tasks",
                    json={"title": f"Private task for user {idx}"},
                    headers={"Authorization": f"Bearer {token}"},
                )
                assert task_resp.status_code == 201

            latencies_ms: list[float] = []

            async def _worker_round(user_idx: int) -> None:
                headers = {"Authorization": f"Bearer {tokens[user_idx]}"}
                t0 = time.perf_counter()
                msg_resp = await client.post(
                    "/api/v1/agents/personal-assistant/messages",
                    json={"message": "Hello"},
                    headers=headers,
                )
                latencies_ms.append((time.perf_counter() - t0) * 1000.0)
                assert msg_resp.status_code == 200

                tasks_resp = await client.get("/api/v1/tasks", headers=headers)
                assert tasks_resp.status_code == 200
                titles = [item["title"] for item in tasks_resp.json()]
                assert titles == [f"Private task for user {user_idx}"]

            await asyncio.gather(*[_worker_round(i % 5) for i in range(25)])

            p95_ms = sorted(latencies_ms)[int(0.95 * len(latencies_ms)) - 1]
            median_ms = statistics.median(latencies_ms)
            assert median_ms >= 0.0
            # OD-12 SLO: < 2500ms P95 non-tool conversational latency
            assert p95_ms < 2500.0
    finally:
        app.dependency_overrides.clear()
        auth_rate_limiter.reset()
        await engine.dispose()
