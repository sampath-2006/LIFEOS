"""Sliding-window rate limiter for authentication endpoints (SEC-11)."""

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from app.config import get_settings


class SlidingWindowRateLimiter:
    """In-memory per-key sliding-window rate limiter (Redis-backed in Phase 2)."""

    def __init__(self, window_seconds: int = 60) -> None:
        self._window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int) -> None:
        """Raise HTTP 429 if ``key`` exceeds ``limit`` calls within the window."""
        if limit <= 0:
            return
        now = time.monotonic()
        cutoff = now - self._window_seconds
        bucket = self._hits[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many authentication attempts. Please retry shortly.",
            )
        bucket.append(now)

    def reset(self) -> None:
        """Clear tracked hits (intended for isolated tests)."""
        self._hits.clear()


auth_rate_limiter = SlidingWindowRateLimiter(window_seconds=60)


def enforce_auth_rate_limit(request: Request) -> None:
    """FastAPI dependency enforcing rate limits on auth endpoints by client IP."""
    settings = get_settings()
    client_host = request.client.host if request.client else "unknown"
    auth_rate_limiter.check(
        f"auth:{client_host}",
        limit=settings.auth_rate_limit_per_minute,
    )
