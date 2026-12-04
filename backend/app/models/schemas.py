"""Pydantic request and response schemas for Core Platform and Phase 2 Agent 1 APIs."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

TaskPriority = Literal["low", "medium", "high", "urgent"]
TaskStatus = Literal["todo", "in_progress", "done", "cancelled"]
ReminderChannel = Literal["fcm", "in_app", "whatsapp"]
ReminderStatus = Literal["pending", "sent", "deferred_quiet_hours", "cancelled", "failed"]
ConfirmationDecision = Literal["approve", "reject"]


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


class AgentStateUpdateRequest(BaseModel):
    """Request to enable or disable Agent 1 for the authenticated user (FR-PA-20)."""

    is_enabled: bool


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


class TaskCreateRequest(BaseModel):
    """Create a task or subtask (FR-PA-07, FR-PA-08)."""

    parent_task_id: UUID | None = None
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    due_at: datetime | None = None
    priority: TaskPriority = "medium"
    category: str | None = Field(default=None, max_length=64)
    recurrence_rule: str | None = Field(default=None, max_length=128)


class TaskUpdateRequest(BaseModel):
    """Partially update an existing task (FR-PA-07, FR-PA-08)."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    due_at: datetime | None = None
    priority: TaskPriority | None = None
    status: TaskStatus | None = None
    category: str | None = Field(default=None, max_length=64)
    recurrence_rule: str | None = Field(default=None, max_length=128)


class TaskResponse(BaseModel):
    """Task representation returned to clients."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    parent_task_id: UUID | None
    title: str
    description: str | None
    due_at: datetime | None
    priority: str
    status: str
    category: str | None
    recurrence_rule: str | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ReminderCreateRequest(BaseModel):
    """Create a scheduled reminder with optional idempotency key (FR-PA-09)."""

    task_id: UUID | None = None
    title: str = Field(min_length=1, max_length=200)
    scheduled_at: datetime
    channel: ReminderChannel = "fcm"
    is_urgent: bool = False
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=128)


class ReminderUpdateRequest(BaseModel):
    """Update a pending reminder schedule, title, or urgency (FR-PA-09)."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    scheduled_at: datetime | None = None
    channel: ReminderChannel | None = None
    is_urgent: bool | None = None


class ReminderResponse(BaseModel):
    """Reminder representation returned to clients."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    task_id: UUID | None
    title: str
    scheduled_at: datetime
    channel: str
    is_urgent: bool
    status: str
    idempotency_key: str
    delivery_outcome: str | None
    created_at: datetime
    updated_at: datetime


class DeviceTokenRegisterRequest(BaseModel):
    """Register or refresh an Android FCM device token (FR-PA-18)."""

    fcm_token: str = Field(min_length=16, max_length=512)
    platform: Literal["android"] = "android"
    device_name: str | None = Field(default=None, max_length=120)


class DeviceTokenResponse(BaseModel):
    """Safe device registration status DTO."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    platform: str
    device_name: str | None
    is_active: bool
    updated_at: datetime


class AgentMessageRequest(BaseModel):
    """Conversational user message sent to Agent 1 (FR-PA-01)."""

    thread_id: str | None = Field(default=None, min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=4000)


class PendingConfirmationCard(BaseModel):
    """Structured confirmation request returned when a consequential action pauses."""

    id: UUID
    action_type: str
    payload_summary: dict[str, Any]
    status: str
    expires_at: datetime


class AgentMessageResponse(BaseModel):
    """Response from Agent 1 conversational turn."""

    thread_id: str
    reply: str
    clarification_needed: bool = False
    confirmation: PendingConfirmationCard | None = None
    actions_executed: list[str] = Field(default_factory=list)


class ChatMessageResponse(BaseModel):
    """Stored conversational turn returned for thread history."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    thread_id: str
    role: str
    content: str
    clarification_needed: bool
    confirmation_id: UUID | None
    created_at: datetime


class ConfirmationDecisionRequest(BaseModel):
    """Approve or reject a pending consequential action (SEC-07, OD-06)."""

    decision: ConfirmationDecision


class ConfirmationDecisionResponse(BaseModel):
    """Outcome of approving or rejecting a pending confirmation."""

    confirmation_id: UUID
    status: str
    reply: str
    actions_executed: list[str] = Field(default_factory=list)


class IntegrationStatusItem(BaseModel):
    """Safe API Integration Center status item (SDD §4.3 — never includes secrets/tokens)."""

    provider: str
    health_status: str
    granted_scopes: list[str]
    selected_calendars: list[str]
    supported_operations: list[str]
    last_sync_at: datetime | None
    last_error: str | None
    last_operation: str | None = None
    last_http_method: str | None = None
    last_http_status: int | None = None
    last_latency_ms: int | None = None
    rate_limit_remaining: int | None = None
    watch_expires_at: datetime | None = None


class IntegrationStatusResponse(BaseModel):
    """API Integration Center response listing configured & connected providers."""

    integrations: list[IntegrationStatusItem]


class OAuthConnectResponse(BaseModel):
    """OAuth 2.0 PKCE authorization initiation payload."""

    provider: str
    authorization_url: str
    state: str


class OAuthCallbackResponse(BaseModel):
    """Result of completing an OAuth 2.0 provider connection."""

    provider: str
    health_status: str
    granted_scopes: list[str]


class WhatsAppLinkRequest(BaseModel):
    """Link an E.164 WhatsApp phone number to the authenticated LIFEOS user (OD-03)."""

    wa_phone_number: str = Field(min_length=7, max_length=32)
    display_name: str | None = Field(default=None, max_length=120)


class WhatsAppLinkResponse(BaseModel):
    """Verified WhatsApp phone link DTO."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    wa_phone_number: str
    display_name: str | None
    is_verified: bool
    created_at: datetime


class CalendarEventResponse(BaseModel):
    """Calendar event DTO returned by /api/v1/calendar/events."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    provider: str
    provider_calendar_id: str
    provider_event_id: str
    title: str
    description: str | None
    start_at: datetime
    end_at: datetime
    timezone: str
    location: str | None
    attendees: list[str]
    meeting_link: str | None
    recurrence_rule: str | None
    provenance: str
    sync_state: str
    last_synced_at: datetime


class CalendarInfoResponse(BaseModel):
    """Available Google calendar summary for multi-calendar selection (OD-07)."""

    calendar_id: str
    summary: str
    primary: bool = False
    selected: bool = False


class SelectedCalendarsUpdateRequest(BaseModel):
    """Update which Google calendars are active for reads and conflict detection (OD-07)."""

    calendar_ids: list[str] = Field(min_length=1, max_length=25)


class BookingResponse(BaseModel):
    """Appointment booking status DTO distinguishing confirmed vs. uncertain outcomes."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    provider: str
    venue_name: str
    venue_place_id: str | None
    category: str
    scheduled_at: datetime
    party_size: int
    status: str
    confirmation_ref: str | None
    provider_terms: str | None
    last_error: str | None
    created_at: datetime
