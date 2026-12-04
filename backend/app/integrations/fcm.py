"""Firebase Cloud Messaging (FCM) notification adapter (FR-PA-18, SDD §4.2)."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import firebase_admin
from firebase_admin import credentials, messaging

from app.config import get_settings


@dataclass(frozen=True)
class PushNotificationResult:
    """Result of attempting to deliver a push notification to registered devices."""

    delivered_count: int
    failed_count: int
    outcome: str


class NotificationDispatcher(Protocol):
    """Abstract push dispatcher interface enabling isolated tests."""

    async def send_to_tokens(
        self,
        tokens: list[str],
        *,
        title: str,
        body: str,
        data: dict[str, str] | None = None,
    ) -> PushNotificationResult:
        """Send a push notification to one or more device tokens."""


class FCMNotificationDispatcher:
    """Firebase Admin SDK push notification dispatcher."""

    def __init__(self, credentials_path: str | None = None) -> None:
        self._credentials_path = credentials_path

    def _ensure_initialized(self) -> bool:
        if firebase_admin._apps:
            return True
        path = self._credentials_path or get_settings().firebase_credentials_path
        if not path or not Path(path).exists():
            return False
        cred = credentials.Certificate(path)
        firebase_admin.initialize_app(cred)
        return True

    async def send_to_tokens(
        self,
        tokens: list[str],
        *,
        title: str,
        body: str,
        data: dict[str, str] | None = None,
    ) -> PushNotificationResult:
        """Send an FCM notification to each active token without leaking tokens in outcome."""
        if not tokens:
            return PushNotificationResult(
                delivered_count=0, failed_count=0, outcome="no_active_devices"
            )
        if not self._ensure_initialized():
            return PushNotificationResult(
                delivered_count=0,
                failed_count=len(tokens),
                outcome="fcm_unconfigured",
            )

        delivered = 0
        failed = 0
        for token in tokens:
            msg = messaging.Message(
                notification=messaging.Notification(title=title, body=body),
                data=data or {},
                token=token,
            )
            try:
                messaging.send(msg)
                delivered += 1
            except Exception:
                failed += 1

        outcome = "delivered" if delivered > 0 and failed == 0 else f"partial:{delivered}/{failed}"
        if delivered == 0:
            outcome = "fcm_delivery_failed"
        return PushNotificationResult(
            delivered_count=delivered, failed_count=failed, outcome=outcome
        )
