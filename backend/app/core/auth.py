"""JWT access token issuance, verification, and FastAPI user dependency (SEC-01)."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID, uuid4

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import get_settings
from app.core.database import get_db_session
from app.models.user import User

_BEARER_SCHEME = HTTPBearer(auto_error=False)


class AccessTokenError(Exception):
    """Raised when a bearer access token is missing, expired, or invalid."""


@dataclass(frozen=True)
class AccessTokenClaims:
    """Validated claims extracted from a LIFEOS access JWT."""

    user_id: UUID
    email: str
    jti: str


def create_access_token(*, user_id: UUID, email: str) -> str:
    """Issue a signed JWT access token for an authenticated user."""
    settings = get_settings()
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=settings.access_token_ttl_minutes)
    payload = {
        "sub": str(user_id),
        "email": email,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "jti": uuid4().hex,
        "type": "access",
    }
    return jwt.encode(
        payload,
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str) -> AccessTokenClaims:
    """Verify and decode a JWT access token strictly validating iss, aud, and type."""
    settings = get_settings()
    try:
        decoded = jwt.decode(
            token,
            settings.jwt_secret_key.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            options={"require": ["sub", "exp", "iat", "iss", "aud", "jti", "type"]},
        )
        if decoded.get("type") != "access":
            raise AccessTokenError("Unexpected token type.")
        return AccessTokenClaims(
            user_id=UUID(str(decoded["sub"])),
            email=str(decoded.get("email", "")),
            jti=str(decoded["jti"]),
        )
    except (InvalidTokenError, ValueError, KeyError) as exc:
        raise AccessTokenError("Invalid or expired access token.") from exc


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_BEARER_SCHEME)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> User:
    """Resolve and validate the authenticated active user for protected endpoints."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        claims = decode_access_token(credentials.credentials)
    except AccessTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    stmt = (
        select(User)
        .options(selectinload(User.agent_states))
        .where(User.id == claims.user_id, User.is_active.is_(True))
    )
    user = (await session.execute(stmt)).scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user
