"""Version 1 API router aggregation (SDD §2.2, §6)."""

from fastapi import APIRouter

from app.api.v1 import agents, auth, calendar, integrations, reminders, tasks, webhooks

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(auth.router)
api_v1_router.include_router(agents.router)
api_v1_router.include_router(tasks.router)
api_v1_router.include_router(reminders.router)
api_v1_router.include_router(integrations.router)
api_v1_router.include_router(calendar.router)
api_v1_router.include_router(webhooks.router)
