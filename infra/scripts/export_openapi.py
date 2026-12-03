"""Export versioned OpenAPI 3.1 contract from FastAPI backend (SDD §2.1, §7.3)."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.main import create_app  # noqa: E402


def main() -> None:
    """Write formatted OpenAPI schema JSON to contracts/openapi/openapi.v1.json."""
    output_path = ROOT / "contracts" / "openapi" / "openapi.v1.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    schema = create_app().openapi()
    output_path.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote OpenAPI schema to {output_path}")


if __name__ == "__main__":
    main()
