"""Lists of threat actors, built from an excerpt of version 365 of MISP's."""

import json
from pathlib import Path
from typing import Any

EXCERPT = Path(__file__).parent / "contract/fixtures/misp-threat-actors-365-excerpt.json"
REPORT = "https://reports.test/actor"


def actor(number: int, name: str, *synonyms: str, **changes: Any) -> dict[str, Any]:
    return {
        "uuid": f"00000000-0000-4000-8000-{number:012}",
        "value": name,
        "description": "",
        "meta": {"synonyms": list(synonyms), "refs": [REPORT]} | changes,
    }


def actor_list(*actors: dict[str, Any], version: int = 365) -> bytes:
    return json.dumps(json.loads(EXCERPT.read_bytes()) | {"version": version, "values": actors}).encode()
