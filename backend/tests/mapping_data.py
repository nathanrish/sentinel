"""Files of mappings from KEV to ATT&CK, built from an excerpt of the edition of 28 July 2025."""

import json
from pathlib import Path
from typing import Any

EXCERPT = Path(__file__).parent / "contract/fixtures/kev-07.28.2025_attack-16.1-excerpt.json"
REPORT = "https://reports.test/one"


def mapping(cve_id: str, technique_id: str, **changes: Any) -> dict[str, Any]:
    return {
        "capability_id": cve_id,
        "attack_object_id": technique_id,
        "mapping_type": "exploitation_technique",
        "comments": "Sent to a public server.",
        "references": [REPORT],
    } | changes


def edition(*mappings: dict[str, Any], updated: str = "08/28/2025", attack: str = "16.1") -> bytes:
    metadata = json.loads(EXCERPT.read_bytes())["metadata"]
    metadata |= {"last_update": updated, "attack_version": attack}
    return json.dumps({"metadata": metadata, "mapping_objects": mappings}).encode()
