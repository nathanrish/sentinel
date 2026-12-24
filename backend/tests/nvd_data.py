"""A stand-in for the NVD API."""

import json
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from urllib.parse import parse_qs, urlsplit

from sentinel.ingestion.adapters import nvd


def record(
    cve_id: str, changed: datetime, status: str = "Analyzed", score: float | None = 9.8, cwe: str = "CWE-79"
) -> dict[str, Any]:
    metric = {
        "source": "nvd@nist.gov",
        "cvssData": {"version": "3.1", "baseScore": score, "vectorString": "CVSS:3.1/AV:N"},
    }
    return {
        "id": cve_id,
        "vulnStatus": status,
        "lastModified": changed.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.000"),
        "metrics": {"cvssMetricV31": [metric]} if score is not None else {},
        "weaknesses": [{"source": "nvd@nist.gov", "description": [{"lang": "en", "value": cwe}]}],
    }


class NvdApi:
    def __init__(self) -> None:
        self.records: dict[str, dict[str, Any]] = {}
        self.pages: list[int] = []
        self.ranges: list[tuple[datetime, datetime]] = []
        self.before_fetch: Callable[[], None] = lambda: None

    def publish(self, *records: dict[str, Any]) -> None:
        self.records |= {item["id"]: item for item in records}

    def fetch(self, url: str) -> bytes:
        self.before_fetch()
        query = {name: values[0] for name, values in parse_qs(urlsplit(url).query).items()}
        found = sorted(self.records.values(), key=lambda item: str(item["id"]))
        if "lastModStartDate" in query:
            first, last = (
                datetime.fromisoformat(query[name]) for name in ("lastModStartDate", "lastModEndDate")
            )
            self.ranges.append((first, last))
            found = [
                item
                for item in found
                if first <= datetime.fromisoformat(item["lastModified"]).replace(tzinfo=UTC) <= last
            ]
        start = int(query["startIndex"])
        self.pages.append(start)
        page = found[start : start + nvd.PAGE_SIZE]
        content = {
            "format": "NVD_CVE",
            "totalResults": len(found),
            "vulnerabilities": [{"cve": item} for item in page],
        }
        return json.dumps(content).encode()
