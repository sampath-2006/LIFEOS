"""Sandbox partner booking adapter supporting confirmed & uncertain states (OD-05, FR-PA-14..15)."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.base import BookingOutcome
from app.models.calendar_booking import Booking


class SandboxBookingAdapter:
    """Deterministic sandbox partner booking adapter with idempotency & outcome honesty."""

    provider_name = "sandbox_booking"

    def __init__(
        self,
        session: AsyncSession,
        *,
        user_id: UUID,
        simulate_uncertain: bool = False,
    ) -> None:
        self._session = session
        self._user_id = user_id
        self._simulate_uncertain = simulate_uncertain

    async def check_availability(
        self, *, venue_name: str, scheduled_at: datetime, party_size: int = 1
    ) -> list[datetime]:
        """Return deterministic available slots around ``scheduled_at``."""
        base = scheduled_at.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
        return [base, base + timedelta(minutes=30), base + timedelta(hours=1)]

    async def create_booking(
        self,
        *,
        venue_name: str,
        venue_place_id: str | None,
        scheduled_at: datetime,
        party_size: int,
        idempotency_key: str,
        category: str = "appointment",
    ) -> tuple[Booking, BookingOutcome]:
        """Create a booking idempotently; never claim success without confirmation ref."""
        existing_stmt = select(Booking).where(
            Booking.user_id == self._user_id,
            Booking.idempotency_key == idempotency_key,
        )
        existing = (await self._session.execute(existing_stmt)).scalar_one_or_none()
        if existing is not None:
            return existing, BookingOutcome(
                status=existing.status,
                confirmation_ref=existing.confirmation_ref,
                provider_terms=existing.provider_terms,
                error_detail=existing.last_error,
            )

        if self._simulate_uncertain:
            booking = Booking(
                user_id=self._user_id,
                provider=self.provider_name,
                venue_name=venue_name,
                venue_place_id=venue_place_id,
                category=category,
                scheduled_at=scheduled_at.astimezone(UTC),
                party_size=party_size,
                status="uncertain",
                confirmation_ref=None,
                provider_terms="Pending partner confirmation; do not retry blindly.",
                idempotency_key=idempotency_key,
                last_error="Provider confirmation timed out.",
            )
            self._session.add(booking)
            await self._session.flush()
            return booking, BookingOutcome(
                status="uncertain",
                confirmation_ref=None,
                provider_terms=booking.provider_terms,
                error_detail=booking.last_error,
            )

        ref = f"SBX-{idempotency_key[:8].upper()}"
        terms = "Free cancellation up to 2 hours before scheduled time."
        booking = Booking(
            user_id=self._user_id,
            provider=self.provider_name,
            venue_name=venue_name,
            venue_place_id=venue_place_id,
            category=category,
            scheduled_at=scheduled_at.astimezone(UTC),
            party_size=party_size,
            status="confirmed",
            confirmation_ref=ref,
            provider_terms=terms,
            idempotency_key=idempotency_key,
        )
        self._session.add(booking)
        await self._session.flush()
        return booking, BookingOutcome(
            status="confirmed",
            confirmation_ref=ref,
            provider_terms=terms,
        )

    async def cancel_booking(
        self, *, confirmation_ref: str, idempotency_key: str
    ) -> BookingOutcome:
        """Cancel a user-owned booking by provider confirmation reference."""
        stmt = select(Booking).where(
            Booking.user_id == self._user_id,
            Booking.confirmation_ref == confirmation_ref,
        )
        booking = (await self._session.execute(stmt)).scalar_one_or_none()
        if booking is None:
            return BookingOutcome(
                status="failed",
                confirmation_ref=None,
                error_detail=f"Booking reference '{confirmation_ref}' not found.",
            )
        booking.status = "cancelled"
        await self._session.flush()
        return BookingOutcome(
            status="cancelled",
            confirmation_ref=confirmation_ref,
            provider_terms="Booking cancelled cleanly.",
        )
