"""KEV catalogues for tests, built from entries of a real one recorded on 23 December 2026."""

import gzip
import json
from pathlib import Path
from typing import Any

RECORDED = Path(__file__).parent / "contract/fixtures/kev-2026-12-23.json.gz"


def recorded_catalogue() -> bytes:
    return gzip.decompress(RECORDED.read_bytes())


def entries(count: int) -> list[dict[str, Any]]:
    vulnerabilities: list[dict[str, Any]] = json.loads(recorded_catalogue())["vulnerabilities"]
    return vulnerabilities[:count]


def catalogue(vulnerabilities: list[dict[str, Any]], released: str = "2026-12-23", **overrides: Any) -> bytes:
    content = {
        "title": "CISA Catalog of Known Exploited Vulnerabilities",
        "catalogVersion": released.replace("-", "."),
        "dateReleased": f"{released}T17:00:00.0000Z",
        "count": len(vulnerabilities),
        "vulnerabilities": vulnerabilities,
    }
    return json.dumps(content | overrides).encode()
