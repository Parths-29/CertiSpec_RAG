"""Export the FastAPI schema to docs/openapi.json."""
import json
from pathlib import Path

from api.app import app

output = Path(__file__).resolve().parents[1] / "docs" / "openapi.json"
output.write_text(json.dumps(app.openapi(), indent=2) + "\n", encoding="utf-8")
print(f"Wrote {output}")
