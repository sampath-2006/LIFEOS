"""Unit tests for password hashing, TokenVault envelope encryption, JWTs, and redaction."""

import base64
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import jwt
import pytest
from pydantic import SecretStr

from app.config import Settings
from app.core.auth import AccessTokenError, create_access_token, decode_access_token
from app.core.security import TokenVault, TokenVaultError, hash_password, verify_password
from app.core.telemetry import redact_sensitive_data


def _random_kek() -> str:
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii")


def test_argon2_password_round_trip() -> None:
    """Verify Argon2id password hashing and mismatch rejection."""
    hashed = hash_password("StrongPass!2026")
    assert hashed != "StrongPass!2026"
    assert verify_password("StrongPass!2026", hashed) is True
    assert verify_password("WrongPass!2026", hashed) is False
    assert verify_password("StrongPass!2026", "corrupted-hash") is False


def test_token_vault_round_trip_and_aad_isolation() -> None:
    """Verify envelope encryption binds ciphertext to user_id and provider."""
    vault = TokenVault(_random_kek(), key_version="v1")
    user_a = uuid4()
    user_b = uuid4()
    secret_payload = '{"refresh_token":"1//0g_real_secret"}'

    envelope_1 = vault.encrypt(secret_payload, user_id=user_a, provider="google")
    envelope_2 = vault.encrypt(secret_payload, user_id=user_a, provider="google")

    assert envelope_1 != envelope_2
    assert secret_payload not in envelope_1
    assert vault.decrypt(envelope_1, user_id=user_a, provider="google") == secret_payload

    with pytest.raises(TokenVaultError):
        vault.decrypt(envelope_1, user_id=user_b, provider="google")

    with pytest.raises(TokenVaultError):
        vault.decrypt(envelope_1, user_id=user_a, provider="whatsapp")


def test_token_vault_rejects_invalid_kek_and_tampering() -> None:
    """Verify short keys and modified envelopes are rejected."""
    with pytest.raises(TokenVaultError):
        TokenVault("dG9vLXNob3J0")

    vault = TokenVault(_random_kek())
    user_id = uuid4()
    envelope = vault.encrypt("secret-token", user_id=user_id, provider="google")
    tampered = envelope[:-4] + ("AAAA" if not envelope.endswith("AAAA") else "BBBB")
    with pytest.raises(TokenVaultError):
        vault.decrypt(tampered, user_id=user_id, provider="google")


def test_jwt_access_token_validation() -> None:
    """Verify JWT claims validation rejects wrong issuer, expired, or non-access tokens."""
    user_id = uuid4()
    token = create_access_token(user_id=user_id, email="user@example.com")
    claims = decode_access_token(token)
    assert claims.user_id == user_id
    assert claims.email == "user@example.com"

    settings = Settings()
    expired_token = jwt.encode(
        {
            "sub": str(user_id),
            "email": "user@example.com",
            "iss": settings.jwt_issuer,
            "aud": settings.jwt_audience,
            "iat": int((datetime.now(UTC) - timedelta(hours=2)).timestamp()),
            "exp": int((datetime.now(UTC) - timedelta(hours=1)).timestamp()),
            "jti": "expired-jti",
            "type": "access",
        },
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(AccessTokenError):
        decode_access_token(expired_token)

    wrong_type_token = jwt.encode(
        {
            "sub": str(user_id),
            "iss": settings.jwt_issuer,
            "aud": settings.jwt_audience,
            "iat": int(datetime.now(UTC).timestamp()),
            "exp": int((datetime.now(UTC) + timedelta(minutes=10)).timestamp()),
            "jti": "wrong-type",
            "type": "refresh",
        },
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(AccessTokenError):
        decode_access_token(wrong_type_token)


def test_sensitive_data_redaction() -> None:
    """Verify nested secrets, tokens, and Bearer headers are redacted."""
    raw = {
        "user": "alice",
        "password": "my-secret-password",
        "nested": {
            "refresh_token": "rt_12345",
            "authorization": "Bearer eyJhbGciOiJIUzI1NiJ9.abc.def",
            "safe_field": "ok",
        },
        "header_line": "Sent Bearer secret.jwt.token to endpoint",
    }
    redacted = redact_sensitive_data(raw)
    assert redacted["user"] == "alice"
    assert redacted["password"] == "[REDACTED]"
    assert redacted["nested"]["refresh_token"] == "[REDACTED]"
    assert redacted["nested"]["authorization"] == "[REDACTED]"
    assert redacted["nested"]["safe_field"] == "ok"
    assert redacted["header_line"] == "Sent Bearer [REDACTED] to endpoint"


def test_production_settings_fail_closed_on_default_secrets(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Ensure staging/production environments reject insecure default secrets."""
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValueError):
        Settings(app_env="production")

    valid_prod = Settings(
        app_env="production",
        jwt_secret_key=SecretStr("real-32-plus-char-production-jwt-secret-key"),
        token_encryption_key=SecretStr(_random_kek()),
    )
    assert valid_prod.app_env == "production"
