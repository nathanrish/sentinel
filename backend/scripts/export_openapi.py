"""Write the API description that the frontend's types are generated from."""

import json
from pathlib import Path

from sentinel.api.app import create_app
from sentinel.platform.config import Settings

OUTPUT = Path(__file__).parents[2] / "frontend/openapi.json"

app = create_app(Settings(database_url="postgresql+psycopg://unused"))
OUTPUT.write_text(json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n")
