"""FastAPI application entrypoint, correlation middleware, and lifespan (SDD §2.2)."""

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from uuid import uuid4

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.config import get_settings
from app.core.database import dispose_engine
from app.core.telemetry import (
    configure_logging,
    configure_telemetry,
    reset_correlation_id,
    set_correlation_id,
)


@asynccontextmanager
async def lifespan(_application: FastAPI) -> AsyncIterator[None]:
    """Initialize structured logging/telemetry on startup and dispose DB pool on shutdown."""
    settings = get_settings()
    configure_logging()
    configure_telemetry(service_name="lifeos-backend", version=settings.app_version)
    yield
    await dispose_engine()


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application instance."""
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        openapi_url="/api/v1/openapi.json",
        docs_url="/api/v1/docs",
        lifespan=lifespan,
    )

    if settings.cors_allowed_origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_allowed_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
            allow_headers=["Authorization", "Content-Type", "X-Correlation-ID"],
        )

    @application.middleware("http")
    async def correlation_id_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        """Bind request correlation ID to structlog context and response headers."""
        incoming_id = request.headers.get("X-Correlation-ID")
        correlation_id = incoming_id.strip() if incoming_id and incoming_id.strip() else uuid4().hex
        token = set_correlation_id(correlation_id)
        structlog.contextvars.bind_contextvars(
            correlation_id=correlation_id,
            method=request.method,
            path=request.url.path,
        )
        try:
            response = await call_next(request)
        finally:
            structlog.contextvars.clear_contextvars()
            reset_correlation_id(token)
        response.headers["X-Correlation-ID"] = correlation_id
        return response

    @application.get("/healthz", tags=["health"])
    def health_check() -> dict[str, str]:
        """Return service liveness status without exposing secrets."""
        return {
            "status": "ok",
            "service": "lifeos-backend",
            "version": settings.app_version,
            "environment": settings.app_env,
        }

    application.include_router(api_v1_router)
    return application


app = create_app()
