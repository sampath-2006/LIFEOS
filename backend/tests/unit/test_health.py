"""Unit tests for Phase 0 backend skeleton."""

from fastapi.testclient import TestClient

from app.main import create_app


def test_healthz_returns_ok() -> None:
    """Verify the /healthz liveness probe responds cleanly."""
    client = TestClient(create_app())
    response = client.get("/healthz")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "lifeos-backend"
