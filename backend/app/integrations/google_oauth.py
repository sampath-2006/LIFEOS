"""Shared Google OAuth 2.0 PKCE & backend token refresh helper (SEC-05, SEC-06)."""

import base64
import hashlib
import json
import secrets
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode
from uuid import UUID

import httpx
import jwt
from jwt import InvalidTokenError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.authz import load_integration_tokens, store_integration_tokens
from app.integrations.base import ProviderIntegrationError
from app.models.integration import IntegrationConnection

GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"  # noqa: S105
GOOGLE_REVOKE_ENDPOINT = "https://oauth2.googleapis.com/revoke"

DEFAULT_GOOGLE_SCOPES = [
    "https://www.googleapis.com/auth/calendar",
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/gmail.send",
]


def _pkce_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def create_google_oauth_request(
    *, user_id: UUID, scopes: list[str] | None = None
) -> tuple[str, str]:
    """Build a Google OAuth 2.0 PKCE authorization URL and signed state token."""
    settings = get_settings()
    if not settings.google_client_id:
        raise ProviderIntegrationError(
            "GOOGLE_CLIENT_ID is not configured on the backend.",
            error_category="unconfigured",
        )

    code_verifier = secrets.token_urlsafe(48)
    now = datetime.now(UTC)
    state_token = jwt.encode(
        {
            "sub": str(user_id),
            "cv": code_verifier,
            "provider": "google",
            "iss": settings.jwt_issuer,
            "aud": "lifeos-oauth-state",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=15)).timestamp()),
        },
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )

    granted = scopes or DEFAULT_GOOGLE_SCOPES
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_oauth_redirect_uri,
        "response_type": "code",
        "scope": " ".join(granted),
        "access_type": "offline",
        "prompt": "consent",
        "code_challenge": _pkce_challenge(code_verifier),
        "code_challenge_method": "S256",
        "state": state_token,
    }
    return f"{GOOGLE_AUTH_ENDPOINT}?{urlencode(params)}", state_token


def verify_oauth_state(
    *, state_token: str, expected_user_id: UUID | None = None
) -> tuple[UUID, str]:
    """Verify signed OAuth state JWT and return ``(user_id, code_verifier)``."""
    settings = get_settings()
    try:
        decoded = jwt.decode(
            state_token,
            settings.jwt_secret_key.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            audience="lifeos-oauth-state",
            options={"require": ["sub", "cv", "exp", "iss", "aud"]},
        )
        user_id = UUID(str(decoded["sub"]))
        if expected_user_id is not None and user_id != expected_user_id:
            raise ProviderIntegrationError(
                "OAuth state user mismatch.", error_category="auth_revoked"
            )
        return user_id, str(decoded["cv"])
    except ProviderIntegrationError:
        raise
    except (InvalidTokenError, ValueError, KeyError) as exc:
        raise ProviderIntegrationError(
            "Invalid or expired OAuth state parameter.",
            error_category="auth_revoked",
        ) from exc


async def exchange_google_code(
    session: AsyncSession,
    *,
    code: str,
    state_token: str,
    expected_user_id: UUID | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> IntegrationConnection:
    """Exchange Google authorization code for tokens and encrypt into TokenVault."""
    settings = get_settings()
    if not settings.google_client_id or not settings.google_client_secret:
        raise ProviderIntegrationError(
            "Google OAuth credentials are not configured on the backend.",
            error_category="unconfigured",
        )

    user_id, code_verifier = verify_oauth_state(
        state_token=state_token, expected_user_id=expected_user_id
    )
    form = {
        "client_id": settings.google_client_id,
        "client_secret": settings.google_client_secret.get_secret_value(),
        "code": code,
        "code_verifier": code_verifier,
        "grant_type": "authorization_code",
        "redirect_uri": settings.google_oauth_redirect_uri,
    }

    async def _post(client: httpx.AsyncClient) -> httpx.Response:
        return await client.post(GOOGLE_TOKEN_ENDPOINT, data=form)

    if http_client is not None:
        resp = await _post(http_client)
    else:
        async with httpx.AsyncClient(timeout=settings.external_http_timeout_seconds) as client:
            resp = await _post(client)

    if resp.status_code >= 400:
        raise ProviderIntegrationError(
            "Failed to exchange Google OAuth authorization code.",
            error_category="auth_revoked",
            status_code=resp.status_code,
        )

    token_data = resp.json()
    expires_in = int(token_data.get("expires_in", 3600))
    payload = {
        "access_token": token_data["access_token"],
        "refresh_token": token_data.get("refresh_token"),
        "expires_at": (datetime.now(UTC) + timedelta(seconds=expires_in)).isoformat(),
    }
    scopes = str(token_data.get("scope", "")).split() or DEFAULT_GOOGLE_SCOPES
    return await store_integration_tokens(
        session,
        user_id=user_id,
        provider="google",
        raw_token_payload=json.dumps(payload),
        granted_scopes=scopes,
        selected_calendars=["primary"],
    )


async def get_valid_google_access_token(
    session: AsyncSession,
    *,
    user_id: UUID,
    http_client: httpx.AsyncClient | None = None,
) -> str:
    """Return a valid Google access token, refreshing and re-encrypting if expired."""
    raw = await load_integration_tokens(session, user_id=user_id, provider="google")
    token_data = json.loads(raw)
    expires_at_raw = token_data.get("expires_at")
    if expires_at_raw:
        expires_at = datetime.fromisoformat(str(expires_at_raw).replace("Z", "+00:00"))
        if expires_at > datetime.now(UTC) + timedelta(seconds=60):
            return str(token_data["access_token"])

    refresh_token = token_data.get("refresh_token")
    settings = get_settings()
    if not refresh_token or not settings.google_client_id or not settings.google_client_secret:
        raise ProviderIntegrationError(
            "Google connection expired. Please reconnect your Google account.",
            error_category="auth_expired",
        )

    form = {
        "client_id": settings.google_client_id,
        "client_secret": settings.google_client_secret.get_secret_value(),
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }

    async def _post(client: httpx.AsyncClient) -> httpx.Response:
        return await client.post(GOOGLE_TOKEN_ENDPOINT, data=form)

    if http_client is not None:
        resp = await _post(http_client)
    else:
        async with httpx.AsyncClient(timeout=settings.external_http_timeout_seconds) as client:
            resp = await _post(client)

    if resp.status_code in {400, 401}:
        stmt = select(IntegrationConnection).where(
            IntegrationConnection.user_id == user_id,
            IntegrationConnection.provider == "google",
        )
        conn = (await session.execute(stmt)).scalar_one_or_none()
        if conn is not None:
            conn.health_status = "reconnect_required"
            conn.last_error = "Google OAuth consent expired or was revoked."
            await session.flush()
        raise ProviderIntegrationError(
            "Google authorization expired or was revoked. Please reconnect Google.",
            error_category="auth_revoked",
            status_code=resp.status_code,
        )

    if resp.status_code >= 400:
        raise ProviderIntegrationError(
            "Unable to refresh Google access token right now.",
            error_category="provider_unavailable",
            status_code=resp.status_code,
        )

    refreshed = resp.json()
    expires_in = int(refreshed.get("expires_in", 3600))
    updated_payload = {
        "access_token": refreshed["access_token"],
        "refresh_token": refreshed.get("refresh_token", refresh_token),
        "expires_at": (datetime.now(UTC) + timedelta(seconds=expires_in)).isoformat(),
    }
    stmt = select(IntegrationConnection).where(
        IntegrationConnection.user_id == user_id,
        IntegrationConnection.provider == "google",
    )
    conn = (await session.execute(stmt)).scalar_one()
    await store_integration_tokens(
        session,
        user_id=user_id,
        provider="google",
        raw_token_payload=json.dumps(updated_payload),
        granted_scopes=list(conn.granted_scopes),
        selected_calendars=list(conn.selected_calendars),
    )
    return str(updated_payload["access_token"])
