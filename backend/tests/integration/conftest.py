from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import Engine

from sentinel.ingestion.domain import FetchError
from sentinel.ingestion.service import CollectionResult, CollectionService, kev_source
from sentinel.platform.config import Settings
from sentinel.provenance.snapshots import FileSnapshotStore


class StubFetcher:
    """Hands over prepared payloads instead of using the network."""

    def __init__(self) -> None:
        self.payload: bytes | Exception = FetchError("The source answered HTTP 404.")
        self.during_fetch: Callable[[], None] = lambda: None

    def fetch(self, _: str) -> bytes:
        self.during_fetch()
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


class Kev:
    """Collects KEV payloads, each one an hour after the last."""

    def __init__(self, engine: Engine, settings: Settings) -> None:
        self.fetcher = StubFetcher()
        self.now = datetime(2026, 12, 23, 18, tzinfo=UTC)
        self.snapshots = FileSnapshotStore(settings.snapshot_dir)
        self.service = CollectionService(engine, self.fetcher, self.snapshots, clock=lambda: self.now)

    def collect(self, payload: bytes | Exception) -> CollectionResult:
        self.now += timedelta(hours=1)
        self.fetcher.payload = payload
        return self.service.collect(kev_source("https://source.test/kev.json"))


@pytest.fixture
def kev(engine: Engine, settings: Settings) -> Kev:
    return Kev(engine, settings)
