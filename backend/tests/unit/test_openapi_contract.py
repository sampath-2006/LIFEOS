"""Verify committed OpenAPI 3.1 contract matches FastAPI application routes (SDD §7.3)."""

import json
from pathlib import Path

from app.main import create_app


def test_openapi_v1_contract_is_up_to_date() -> None:
    """Fail if routes/schemas diverge from contracts/openapi/openapi.v1.json."""
    contract_path = (
        Path(__file__).resolve().parents[3] / "contracts" / "openapi" / "openapi.v1.json"
    )
    assert contract_path.exists(), "contracts/openapi/openapi.v1.json must exist."

    expected = json.loads(contract_path.read_text(encoding="utf-8"))
    actual = create_app().openapi()
    assert actual == expected
