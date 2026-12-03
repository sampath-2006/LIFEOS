"""Version 1 API router aggregation (SDD §2.2, §6)."""

from fastapi import APIRouter

from app.api.v1 import auth

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(auth.router)
