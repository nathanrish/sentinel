from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, update
from tests.cve_data import NOW, CveList
from tests.epss_data import EpssFiles
from tests.integration.conftest import Kev
from tests.integration.test_cve_collection import cvss, record
from tests.kev_data import catalogue, entries

from sentinel.ingestion.cve_collection import CveCollector, CveListOptions
from sentinel.ingestion.epss_collection import EpssCollector, EpssOptions
from sentinel.intelligence.overview import (
    FORMAT,
    SCORE_BANDS,
    WEEKS,
    Overview,
    OverviewRow,
    build_overview,
    refresh_overview,
)
from sentinel.platform.db import SessionFactory

URL = "/api/v1/overview"
LATEST = date(2026, 12, 24)
OLD_MODEL = "v2025.03.14"

type Build = Callable[[], Overview]


@pytest.fixture
def load_cves(engine: Engine) -> Callable[..., None]:
    def load(*records: dict[str, Any]) -> None:
        files = CveList()
        files.publish_archive(*records)
        CveCollector(engine, files, CveListOptions(), clock=lambda: NOW).collect()

    return load


@pytest.fixture
def build(session_factory: SessionFactory) -> Build:
    def run() -> Overview:
        with session_factory() as session:
            return build_overview(session, NOW)

    return run


@pytest.mark.case("S7-01.1")
def test_counts_cves_by_severity_week_and_score(load_cves: Callable[..., None], build: Build) -> None:
    rejected = record(1006)
    rejected["cveMetadata"]["state"] = "REJECTED"
    load_cves(
        record(1001, metrics=[cvss(9.8)]),
        record(1002, metrics=[cvss(10.0)]),
        record(1003, metrics=[cvss(5.4)]),
        record(1004),
        # Outside the weeks shown, but part of the totals.
        record(1005, published="2020-01-01", metrics=[cvss(9.1)]),
        rejected,
    )
    overview = build()
    assert [(item.severity, item.count) for item in overview.severities] == [
        ("critical", 3),
        ("medium", 1),
        (None, 1),
    ]
    weeks = {week.week_start: week for week in overview.landscape}
    assert len(overview.landscape) == WEEKS
    assert overview.landscape[-1].week_start == date(2026, 12, 21)
    week = weeks[date(2026, 11, 30)]
    assert {band: count for band, count in enumerate(week.scored) if count} == {10: 1, SCORE_BANDS - 1: 2}
    assert week.unscored == 1
    assert sum(sum(item.scored) + item.unscored for item in overview.landscape) == 4


@pytest.mark.case("S7-01.2")
def test_lists_each_exploited_cve_with_separate_signals(
    kev: Kev, engine: Engine, load_cves: Callable[..., None], build: Build
) -> None:
    items = entries(24)
    for number, item in enumerate(items, 1001):
        item |= {"cveID": f"CVE-2026-{number}", "dateAdded": f"2026-11-{number - 1000:02}"}
    kev.collect(catalogue(items))
    kev.collect(catalogue(items[:-1]))
    load_cves(record(1001, metrics=[cvss(8.8)]))
    files = EpssFiles()
    files.publish(LATEST, {"CVE-2026-1001": 0.25})
    EpssCollector(engine, files, EpssOptions(backfill_days=0)).collect()

    exploited = build().exploited
    # Newest first, without the one that CISA removed.
    assert [item.cve_id for item in exploited] == [f"CVE-2026-{number}" for number in range(1023, 1000, -1)]
    scored = exploited[-1]
    assert (scored.published_on, scored.date_added) == (date(2026, 12, 1), date(2026, 11, 1))
    assert (scored.cvss_score, scored.cvss_severity) == (8.8, "high")
    assert (scored.cvss_version, scored.cvss_provider) == ("3.1", "acme")
    assert scored.epss_score == pytest.approx(0.25)
    # Not collected is null, not zero.
    assert (exploited[0].cvss_score, exploited[0].epss_score, exploited[0].published_on) == (None, None, None)


@pytest.mark.case("S7-01.3")
def test_returns_the_stored_overview_or_builds_one(
    client: TestClient, session_factory: SessionFactory, kev: Kev
) -> None:
    empty = client.get(URL).json()
    assert (empty["severities"], empty["landscape"], empty["exploited"], empty["epss"]) == ([], [], [], None)

    refresh_overview(session_factory)
    kev.collect(catalogue(entries(3)))
    stored = client.get(URL).json()
    assert stored["exploited"] == []
    assert client.get(URL).json()["built_at"] == stored["built_at"]

    refresh_overview(session_factory)
    newer = client.get(URL).json()
    assert len(newer["exploited"]) == 3
    assert newer["built_at"] > stored["built_at"]

    # The code that reads this one expects another shape.
    with session_factory.begin() as session:
        session.execute(update(OverviewRow).values(format=FORMAT - 1, content={}))
    assert len(client.get(URL).json()["exploited"]) == 3


@pytest.mark.case("S7-01.5")
@pytest.mark.parametrize("model", [None, OLD_MODEL])
def test_lists_the_largest_rises_within_one_model(
    engine: Engine, load_cves: Callable[..., None], build: Build, model: str | None
) -> None:
    load_cves(*(record(number) for number in range(1001, 1005)))
    files = EpssFiles()
    start = LATEST - timedelta(days=9)
    scores = {"CVE-2026-1001": 0.1, "CVE-2026-1002": 0.1, "CVE-2026-1003": 0.5}
    for offset in range(10):
        day = start + timedelta(days=offset)
        if day == LATEST - timedelta(days=3):
            # 1004 is new and has nothing to compare with.
            scores |= {"CVE-2026-1001": 0.2, "CVE-2026-1002": 0.7, "CVE-2026-1003": 0.4, "CVE-2026-1004": 0.9}
        old = model is not None and day < LATEST - timedelta(days=3)
        files.publish(day, scores, **({"model": OLD_MODEL} if old else {}))
    EpssCollector(engine, files, EpssOptions(backfill_days=9)).collect()

    epss = build().epss
    assert epss is not None
    assert (epss.day, epss.rises_since) == (LATEST, LATEST - timedelta(days=7))
    if model:
        assert epss.rises is None
    else:
        assert epss.rises is not None
        assert [item.cve_id for item in epss.rises] == ["CVE-2026-1002", "CVE-2026-1001"]
        assert (epss.rises[0].before, epss.rises[0].after) == pytest.approx((0.1, 0.7))
        assert (epss.rises[0].name, epss.rises[0].exploited) == ("Flaw 1002", False)
