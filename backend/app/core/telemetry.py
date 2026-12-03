"""Structured logging with PII/secret redaction and OpenTelemetry setup (NFR-09, §6.3)."""

import contextvars
import re
from collections.abc import MutableMapping
from typing import Any
from uuid import uuid4

import structlog
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider

_CORRELATION_ID_VAR: contextvars.ContextVar[str] = contextvars.ContextVar(
    "correlation_id", default=""
)

_SENSITIVE_KEY_MARKERS = (
    "password",
    "token",
    "secret",
    "authorization",
    "api_key",
    "apikey",
    "encrypted",
    "credential",
    "raw_prompt",
    "email_body",
    "cookie",
)
_BEARER_PATTERN = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9\-._~+/]+=*")
_REDACTED = "[REDACTED]"


def get_correlation_id() -> str:
    """Return active request correlation ID, generating one if unset."""
    current = _CORRELATION_ID_VAR.get()
    if not current:
        current = uuid4().hex
        _CORRELATION_ID_VAR.set(current)
    return current


def set_correlation_id(correlation_id: str) -> contextvars.Token[str]:
    """Bind a correlation ID to the active async context."""
    return _CORRELATION_ID_VAR.set(correlation_id)


def reset_correlation_id(token: contextvars.Token[str]) -> None:
    """Reset correlation ID contextvar to its previous value."""
    _CORRELATION_ID_VAR.reset(token)


def redact_sensitive_data(value: Any) -> Any:
    """Recursively redact secrets, tokens, and sensitive fields from structured logs/audits."""
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for key, item in value.items():
            key_lower = str(key).lower()
            if any(marker in key_lower for marker in _SENSITIVE_KEY_MARKERS):
                sanitized[str(key)] = _REDACTED
            else:
                sanitized[str(key)] = redact_sensitive_data(item)
        return sanitized
    if isinstance(value, list):
        return [redact_sensitive_data(item) for item in value]
    if isinstance(value, str):
        return _BEARER_PATTERN.sub("Bearer [REDACTED]", value)
    return value


def _redacting_processor(
    _logger: Any, _method_name: str, event_dict: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    """Structlog processor stripping sensitive fields from every log event."""
    result = redact_sensitive_data(dict(event_dict))
    return result if isinstance(result, dict) else {"event": _REDACTED}


def configure_logging() -> None:
    """Configure structlog JSON output with contextvars and redaction."""
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            _redacting_processor,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(20),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def configure_telemetry(service_name: str = "lifeos-backend", version: str = "0.1.0") -> None:
    """Initialize OpenTelemetry tracer provider if not already configured."""
    current = trace.get_tracer_provider()
    if isinstance(current, TracerProvider):
        return
    resource = Resource.create({"service.name": service_name, "service.version": version})
    trace.set_tracer_provider(TracerProvider(resource=resource))
