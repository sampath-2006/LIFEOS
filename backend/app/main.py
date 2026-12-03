"""FastAPI application entrypoint for LIFEOS (Phase 0 skeleton)."""

from fastapi import FastAPI

from app.config import get_settings


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application instance."""
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        openapi_url="/api/v1/openapi.json",
        docs_url="/api/v1/docs",
    )

    @application.get("/healthz", tags=["health"])
    def health_check() -> dict[str, str]:
        """Return service liveness status without exposing secrets."""
        return {
            "status": "ok",
            "service": "lifeos-backend",
            "version": settings.app_version,
            "environment": settings.app_env,
        }

    return application


app = create_app()
