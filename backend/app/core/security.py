"""Password hashing, opaque token generation, and envelope encryption (SEC-01, SEC-05)."""

import base64
import hashlib
import json
import secrets
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHash, VerificationError, VerifyMismatchError
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_PASSWORD_HASHER = PasswordHasher()
_NONCE_BYTES = 12
_DEK_BYTES = 32


class TokenVaultError(Exception):
    """Raised when OAuth token encryption or decryption fails."""


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _PASSWORD_HASHER.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2id hash."""
    try:
        return _PASSWORD_HASHER.verify(password_hash, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHash):
        return False


def generate_refresh_token() -> str:
    """Generate a high-entropy opaque refresh token."""
    return secrets.token_urlsafe(48)


def hash_refresh_token(refresh_token: str) -> str:
    """Hash an opaque refresh token using SHA-256 for storage."""
    return hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()


def _decode_kek(raw_kek: str) -> bytes:
    """Decode and validate a base64url-encoded 256-bit key-encryption key."""
    try:
        key_bytes = base64.urlsafe_b64decode(raw_kek.encode("ascii"))
    except Exception as exc:
        raise TokenVaultError("Invalid TOKEN_ENCRYPTION_KEY encoding.") from exc
    if len(key_bytes) != _DEK_BYTES:
        raise TokenVaultError("TOKEN_ENCRYPTION_KEY must decode to exactly 32 bytes (AES-256).")
    return key_bytes


class TokenVault:
    """Envelope encryption vault for OAuth tokens and provider secrets (SEC-05).

    Each record uses a fresh 256-bit data-encryption key (DEK) wrapped by the
    configured key-encryption key (KEK), with AAD bound to ``user_id`` and
    ``provider`` to prevent cross-tenant or cross-provider ciphertext swapping.
    """

    def __init__(self, kek_b64: str, key_version: str = "v1") -> None:
        self._kek = AESGCM(_decode_kek(kek_b64))
        self._key_version = key_version

    @staticmethod
    def _aad(scope: str, user_id: UUID, provider: str, version: str) -> bytes:
        return f"lifeos:{scope}:{version}:{user_id}:{provider}".encode()

    def encrypt(self, plaintext: str, *, user_id: UUID, provider: str) -> str:
        """Encrypt provider credentials into a versioned envelope string."""
        dek = secrets.token_bytes(_DEK_BYTES)
        data_nonce = secrets.token_bytes(_NONCE_BYTES)
        dek_nonce = secrets.token_bytes(_NONCE_BYTES)

        ciphertext = AESGCM(dek).encrypt(
            data_nonce,
            plaintext.encode("utf-8"),
            self._aad("token", user_id, provider, self._key_version),
        )
        wrapped_dek = self._kek.encrypt(
            dek_nonce,
            dek,
            self._aad("dek", user_id, provider, self._key_version),
        )

        payload = {
            "v": self._key_version,
            "dn": base64.b64encode(data_nonce).decode("ascii"),
            "kn": base64.b64encode(dek_nonce).decode("ascii"),
            "wk": base64.b64encode(wrapped_dek).decode("ascii"),
            "ct": base64.b64encode(ciphertext).decode("ascii"),
        }
        encoded = base64.urlsafe_b64encode(
            json.dumps(payload, separators=(",", ":")).encode("utf-8")
        ).decode("ascii")
        return f"{self._key_version}:{encoded}"

    def decrypt(self, envelope: str, *, user_id: UUID, provider: str) -> str:
        """Decrypt and authenticate an encrypted credential envelope."""
        try:
            version, encoded = envelope.split(":", 1)
            if version != self._key_version:
                raise TokenVaultError(f"Unsupported key version: {version}")
            payload = json.loads(base64.urlsafe_b64decode(encoded.encode("ascii")).decode("utf-8"))
            data_nonce = base64.b64decode(payload["dn"])
            dek_nonce = base64.b64decode(payload["kn"])
            wrapped_dek = base64.b64decode(payload["wk"])
            ciphertext = base64.b64decode(payload["ct"])
        except TokenVaultError:
            raise
        except Exception as exc:
            raise TokenVaultError("Malformed encrypted token envelope.") from exc

        try:
            dek = self._kek.decrypt(
                dek_nonce,
                wrapped_dek,
                self._aad("dek", user_id, provider, version),
            )
            plaintext_bytes = AESGCM(dek).decrypt(
                data_nonce,
                ciphertext,
                self._aad("token", user_id, provider, version),
            )
        except InvalidTag as exc:
            raise TokenVaultError(
                "Token decryption failed authentication or tenant binding check."
            ) from exc

        return plaintext_bytes.decode("utf-8")
