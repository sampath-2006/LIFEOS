"""Pydantic request and response schemas for Phase 1 Core Platform API."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    """User account registration payload."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=120)
    timezone: str = Field(default="UTC", min_length=1, max_length=64)


class LoginRequest(BaseModel):
    """Email/password authentication payload."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    device_info: str | None = Field(default=None, max_length=200)


class RefreshRequest(BaseModel):
    """Refresh token rotation payload."""

    refresh_token: str = Field(min_length=16, max_length=512)


class LogoutRequest(BaseModel):
    """Logout / refresh session revocation payload."""

    refresh_token: str = Field(min_length=16, max_length=512)


class TokenPairResponse(BaseModel):
    """JWT access token and opaque refresh token response."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"  # noqa: S105
    expires_in_seconds: int


class AgentStateResponse(BaseModel):
    """Enabled/disabled state of an agent for the authenticated user."""

    model_config = ConfigDict(from_attributes=True)

    agent_key: str
    is_enabled: bool
    updated_at: datetime


class UserProfileResponse(BaseModel):
    """Safe authenticated user profile DTO (excludes password_hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: EmailStr
    full_name: str
    timezone: str
    quiet_hours_start: str | None
    quiet_hours_end: str | None
    quiet_hours_urgent_bypass: bool
    is_active: bool
    created_at: datetime
    agent_states: list[AgentStateResponse] = Field(default_factory=list)


class AuthResponse(BaseModel):
    """Combined auth token pair and user profile returned on register/login."""

    tokens: TokenPairResponse
    user: UserProfileResponse


class IntegrationSummaryExport(BaseModel):
    """Safe integration connection summary for JSON export (never includes encrypted_tokens)."""

    provider: str
    granted_scopes: list[str]
    selected_calendars: list[str]
    health_status: str
    last_sync_at: datetime | None


class SharedMemoryExportItem(BaseModel):
    """Shared memory item representation in user data export."""

    id: UUID
    category: str
    content: dict[str, Any]
    provenance: str
    allowed_agents: list[str]
    expires_at: datetime | None
    created_at: datetime


class UserDataExportResponse(BaseModel):
    """Complete JSON export of user-scoped data (OD-09, SEC-12)."""

    exported_at: datetime
    user: UserProfileResponse
    integrations: list[IntegrationSummaryExport]
    shared_memory: list[SharedMemoryExportItem]
