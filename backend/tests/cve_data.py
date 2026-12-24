"""A stand-in for the CVE List, and six of its records, recorded on 24 December 2026."""

import io
import json
import zipfile
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from sentinel.ingestion.adapters.cve_list import CHANGE_LOG_URL, archive_url, record_url
from sentinel.ingestion.domain import NotFoundError

NOW = datetime(2026, 12, 24, 10, tzinfo=UTC)
RECORDED = Path(__file__).parent / "contract/fixtures/cve"


def recorded_records() -> list[dict[str, Any]]:
    return [json.loads(path.read_bytes()) for path in sorted(RECORDED.iterdir())]


def _id(item: dict[str, Any]) -> str:
    return str(item["cveMetadata"]["cveId"])


class CveList:
    """Stands in for the CVE List's addresses."""

    def __init__(self) -> None:
        self.now = NOW
        self.files: dict[str, bytes] = {}
        self.requested: list[str] = []

    def publish_archive(self, *records: dict[str, Any], day: datetime | None = None) -> None:
        inner = io.BytesIO()
        with zipfile.ZipFile(inner, "w") as file:
            file.writestr("cves/delta.json", "{}")
            for item in records:
                file.writestr(f"cves/{_id(item)}.json", json.dumps(item))
        outer = io.BytesIO()
        with zipfile.ZipFile(outer, "w") as file:
            file.writestr("cves.zip", inner.getvalue())
        self.files[archive_url((day or self.now).date())] = outer.getvalue()

    def publish_changes(self, *records: dict[str, Any], log_starts: datetime | None = None) -> None:
        for item in records:
            self.files[record_url(_id(item))] = json.dumps(item).encode()
        start = log_starts or NOW - timedelta(days=30)
        log = [
            {"fetchTime": self.now.isoformat(), "new": [], "updated": [{"cveId": _id(r)} for r in records]},
            {"fetchTime": start.isoformat(), "new": [], "updated": []},
        ]
        self.files[CHANGE_LOG_URL] = json.dumps(log).encode()

    def fetch(self, url: str) -> bytes:
        self.requested.append(url)
        if url not in self.files:
            raise NotFoundError("The source answered HTTP 404.")
        return self.files[url]

    def stream(self, url: str) -> Iterator[bytes]:
        yield self.fetch(url)
