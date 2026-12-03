"""Authentication, session management, data export, and account deletion routes (SEC-01, OD-09)."""

from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import get_settings
from app.core.audit import record_audit_event
from app.core.auth import create_access_token, get_current_user
from app.core.authz import list_user_owned
from app.core.database import get_db_session
from app.core.rate_limit import enforce_auth_rate_limit
from app.core.security import (
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.models.integration import IntegrationConnection
from app.models.schemas import (
    AuthResponse,
    IntegrationSummaryExport,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    SharedMemoryExportItem,
    TokenPairResponse,
    UserDataExportResponse,
    UserProfileResponse,
)
from app.models.shared_memory import SharedMemoryItem
from app.models.user import AgentState, AuthSession, User

router = APIRouter(prefix="/auth", tags=["auth"])


def _as_utc(value: datetime) -> datetime:
    """Normalize naive datetimes (e.g. SQLite round-trips) to UTC."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


async def _issue_session_tokens(
    session: AsyncSession,
    *,
    user: User,
    device_info: str | None = None,
) -> TokenPairResponse:
    """Create a persisted refresh session and return an access/refresh token pair."""
    settings = get_settings()
    raw_refresh = generate_refresh_token()
    expires_at = datetime.now(UTC) + timedelta(days=settings.refresh_token_ttl_days)
    auth_session = AuthSession(
        user_id=user.id,
        refresh_token_hash=hash_refresh_token(raw_refresh),
        device_info=device_info,
        expires_at=expires_at,
    )
    session.add(auth_session)
    await session.flush()

    access_token = create_access_token(user_id=user.id, email=user.email)
    return TokenPairResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        expires_in_seconds=settings.access_token_ttl_minutes * 60,
    )


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def register_user(
    payload: RegisterRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AuthResponse:
    """Register a new LIFEOS user account and initialize Agent 1 state."""
    normalized_email = payload.email.strip().lower()
    existing_stmt = select(User.id).where(User.email == normalized_email)
    if (await session.execute(existing_stmt)).scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=normalized_email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        timezone=payload.timezone.strip(),
    )
    session.add(user)
    try:
        await session.flush()
    except IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from exc

    agent_state = AgentState(
        user_id=user.id,
        agent_key="personal_assistant",
        is_enabled=True,
    )
    session.add(agent_state)
    await session.flush()

    tokens = await _issue_session_tokens(session, user=user)
    await record_audit_event(
        session,
        actor="user",
        action_type="auth.register",
        result="success",
        user_id=user.id,
        resource_type="user",
        resource_id=str(user.id),
    )

    loaded_stmt = select(User).options(selectinload(User.agent_states)).where(User.id == user.id)
    loaded_user = (await session.execute(loaded_stmt)).scalar_one()
    return AuthResponse(
        tokens=tokens,
        user=UserProfileResponse.model_validate(loaded_user),
    )


@router.post(
    "/login",
    response_model=AuthResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def login_user(
    payload: LoginRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AuthResponse:
    """Authenticate an existing user and create a refresh session."""
    normalized_email = payload.email.strip().lower()
    stmt = (
        select(User).options(selectinload(User.agent_states)).where(User.email == normalized_email)
    )
    user = (await session.execute(stmt)).scalar_one_or_none()

    if (
        user is None
        or not user.is_active
        or not verify_password(payload.password, user.password_hash)
    ):
        await record_audit_event(
            session,
            actor="anonymous",
            action_type="auth.login",
            result="denied",
            user_id=user.id if user is not None else None,
            metadata={"reason": "invalid_credentials"},
        )
        await session.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    tokens = await _issue_session_tokens(session, user=user, device_info=payload.device_info)
    await record_audit_event(
        session,
        actor="user",
        action_type="auth.login",
        result="success",
        user_id=user.id,
        resource_type="auth_session",
    )
    return AuthResponse(
        tokens=tokens,
        user=UserProfileResponse.model_validate(user),
    )


@router.post(
    "/refresh",
    response_model=TokenPairResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def refresh_tokens(
    payload: RefreshRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> TokenPairResponse:
    """Rotate a valid refresh token; revoke all user sessions if token reuse is detected."""
    token_hash = hash_refresh_token(payload.refresh_token)
    stmt = select(AuthSession).where(AuthSession.refresh_token_hash == token_hash)
    auth_session = (await session.execute(stmt)).scalar_one_or_none()

    if auth_session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
        )

    now = datetime.now(UTC)
    if auth_session.revoked_at is not None:
        # Replay of a rotated/revoked token: revoke all active sessions for safety.
        await session.execute(
            update(AuthSession)
            .where(AuthSession.user_id == auth_session.user_id, AuthSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        await record_audit_event(
            session,
            actor="system",
            action_type="auth.refresh_reuse_detected",
            result="denied",
            user_id=auth_session.user_id,
            resource_type="auth_session",
            resource_id=str(auth_session.id),
        )
        await session.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has been revoked.",
        )

    if _as_utc(auth_session.expires_at) <= now:
        auth_session.revoked_at = now
        await session.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired.",
        )

    user_stmt = select(User).where(User.id == auth_session.user_id, User.is_active.is_(True))
    user = (await session.execute(user_stmt)).scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive.",
        )

    auth_session.revoked_at = now
    new_tokens = await _issue_session_tokens(
        session, user=user, device_info=auth_session.device_info
    )
    await record_audit_event(
        session,
        actor="user",
        action_type="auth.refresh",
        result="success",
        user_id=user.id,
        resource_type="auth_session",
        resource_id=str(auth_session.id),
    )
    return new_tokens


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout_user(
    payload: LogoutRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> None:
    """Revoke the supplied refresh session belonging to the authenticated user."""
    token_hash = hash_refresh_token(payload.refresh_token)
    stmt = select(AuthSession).where(
        AuthSession.refresh_token_hash == token_hash,
        AuthSession.user_id == current_user.id,
    )
    auth_session = (await session.execute(stmt)).scalar_one_or_none()
    if auth_session is not None and auth_session.revoked_at is None:
        auth_session.revoked_at = datetime.now(UTC)

    await record_audit_event(
        session,
        actor="user",
        action_type="auth.logout",
        result="success",
        user_id=current_user.id,
    )


@router.get("/me", response_model=UserProfileResponse)
async def get_my_profile(
    current_user: Annotated[User, Depends(get_current_user)],
) -> UserProfileResponse:
    """Return the authenticated user's profile and agent states."""
    return UserProfileResponse.model_validate(current_user)


@router.get("/export", response_model=UserDataExportResponse)
async def export_my_data(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> UserDataExportResponse:
    """Export all user-scoped records as JSON while excluding hashes and secrets (OD-09)."""
    connections = await list_user_owned(session, IntegrationConnection, user_id=current_user.id)
    memory_items = await list_user_owned(session, SharedMemoryItem, user_id=current_user.id)

    await record_audit_event(
        session,
        actor="user",
        action_type="account.export",
        result="success",
        user_id=current_user.id,
    )

    return UserDataExportResponse(
        exported_at=datetime.now(UTC),
        user=UserProfileResponse.model_validate(current_user),
        integrations=[
            IntegrationSummaryExport(
                provider=conn.provider,
                granted_scopes=list(conn.granted_scopes),
                selected_calendars=list(conn.selected_calendars),
                health_status=conn.health_status,
                last_sync_at=conn.last_sync_at,
            )
            for conn in connections
        ],
        shared_memory=[
            SharedMemoryExportItem(
                id=item.id,
                category=item.category,
                content=dict(item.content),
                provenance=item.provenance,
                allowed_agents=list(item.allowed_agents),
                expires_at=item.expires_at,
                created_at=item.created_at,
            )
            for item in memory_items
        ],
    )


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_my_account(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> None:
    """Immediately hard-delete the user account and all cascaded records (OD-09, SEC-12)."""
    await session.delete(current_user)
    await session.flush()
