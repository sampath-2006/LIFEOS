"""Generate local development cryptographic secrets for .env (never commit output)."""

import base64
import secrets


def main() -> None:
    """Print local development JWT secret and AES-256 key-encryption key."""
    jwt_secret = secrets.token_urlsafe(48)
    token_kek = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii")
    print("# Copy into local .env (never commit .env to Git)")
    print(f"JWT_SECRET_KEY={jwt_secret}")
    print(f"TOKEN_ENCRYPTION_KEY={token_kek}")


if __name__ == "__main__":
    main()
