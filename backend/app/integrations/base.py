"""Provider-neutral external integration interfaces and normalized DTOs (SDD §4.2, NFR-06)."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol


class ProviderIntegrationError(Exception):
    """Typed error raised by external provider adapters for clean failure handling (FR-PA-22)."""

    def __init__(
        self,
        message: str,
        *,
        error_category: str = "provider_unavailable",
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.error_category = error_category
        self.status_code = status_code


@dataclass(frozen=True)
class CalendarSummary:
    """Normalized calendar metadata from a calendar provider (OD-07)."""

    calendar_id: str
    summary: str
    primary: bool = False


@dataclass(frozen=True)
class CalendarEventData:
    """Normalized calendar event representation."""

    provider_calendar_id: str
    provider_event_id: str
    title: str
    start_at: datetime
    end_at: datetime
    timezone: str = "UTC"
    description: str | None = None
    location: str | None = None
    attendees: list[str] = field(default_factory=list)
    meeting_link: str | None = None
    recurrence_rule: str | None = None
    etag: str | None = None


@dataclass(frozen=True)
class CalendarConflict:
    """Detected overlap between a proposed slot and an existing calendar event (FR-PA-05)."""

    conflicting_event_id: str
    calendar_id: str
    title: str
    start_at: datetime
    end_at: datetime


@dataclass(frozen=True)
class EmailMessageSummary:
    """Normalized email summary with untrusted content metadata (FR-PA-10, §6.4)."""

    message_id: str
    thread_id: str
    sender: str
    subject: str
    snippet_untrusted: str
    received_at: str | None = None


@dataclass(frozen=True)
class EmailDraftData:
    """Normalized created email draft result (FR-PA-11)."""

    draft_id: str
    recipient: str
    subject: str


@dataclass(frozen=True)
class PlaceCandidate:
    """Normalized location/venue candidate from Maps/Places discovery (FR-PA-13)."""

    place_id: str
    name: str
    formatted_address: str
    category: str | None = None
    rating: float | None = None
    website_uri: str | None = None


@dataclass(frozen=True)
class BookingOutcome:
    """Normalized booking execution result distinguishing confirmed vs. uncertain (FR-PA-15)."""

    status: str  # "confirmed" | "uncertain" | "cancelled" | "failed"
    confirmation_ref: str | None
    provider_terms: str | None = None
    error_detail: str | None = None


class CalendarProvider(Protocol):
    """Provider-neutral calendar interface."""

    async def list_calendars(self) -> list[CalendarSummary]: ...

    async def list_events(
        self, *, calendar_id: str, time_min: datetime, time_max: datetime
    ) -> list[CalendarEventData]: ...

    async def create_event(
        self,
        *,
        calendar_id: str,
        title: str,
        start_at: datetime,
        end_at: datetime,
        timezone: str,
        description: str | None = None,
        attendees: list[str] | None = None,
    ) -> CalendarEventData: ...

    async def update_event(
        self,
        *,
        calendar_id: str,
        event_id: str,
        title: str | None = None,
        start_at: datetime | None = None,
        end_at: datetime | None = None,
    ) -> CalendarEventData: ...

    async def delete_event(self, *, calendar_id: str, event_id: str) -> None: ...


class EmailProvider(Protocol):
    """Provider-neutral email interface."""

    async def search_messages(
        self, *, query: str, max_results: int = 5
    ) -> list[EmailMessageSummary]: ...

    async def create_draft(self, *, recipient: str, subject: str, body: str) -> EmailDraftData: ...

    async def send_message(self, *, recipient: str, subject: str, body: str) -> str: ...


class PlacesDiscoveryProvider(Protocol):
    """Provider-neutral venue/places discovery interface."""

    async def search_places(self, *, query: str, max_results: int = 5) -> list[PlaceCandidate]: ...


class BookingProvider(Protocol):
    """Provider-neutral appointment booking interface."""

    provider_name: str

    async def check_availability(
        self, *, venue_name: str, scheduled_at: datetime, party_size: int = 1
    ) -> list[datetime]: ...

    async def create_booking(
        self,
        *,
        venue_name: str,
        venue_place_id: str | None,
        scheduled_at: datetime,
        party_size: int,
        idempotency_key: str,
    ) -> BookingOutcome: ...

    async def cancel_booking(
        self, *, confirmation_ref: str, idempotency_key: str
    ) -> BookingOutcome: ...
