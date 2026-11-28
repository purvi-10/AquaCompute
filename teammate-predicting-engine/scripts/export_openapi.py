"""Export OpenAPI 3.1 schema from the FastAPI application to docs/openapi.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.main import create_app


def main() -> int:
    app = create_app()
    schema = app.openapi()
    out_path = PROJECT_ROOT / "docs" / "openapi.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
    print(f"Exported OpenAPI schema ({len(schema.get('paths', {}))} paths) to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
