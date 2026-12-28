from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event, select
from tests.epss_data import MODEL, EpssFiles
from tests.integration.conftest import Kev
from tests.kev_data import catalogue, entries

from sentinel.ingestion import epss_collection
from sentinel.ingestion.adapters.epss import CURRENT_URL, file_url
from sentinel.ingestion.epss_collection import EpssCollector, EpssOptions
from sentinel.ingestion.runs import CollectionResult
from sentinel.intelligence.models import CveRecordRow, EpssChangeRow, EpssDayRow
from sentinel.platform.db import SessionFactory
from sentinel.provenance.models import SourceRun

URL = "/api/v1/vulnerabilities"
NOW = datetime(2026, 12, 24, 14, tzinfo=UTC)
FIRST, SECOND, THIRD, FOURTH = (date(2026, 12, day) for day in range(21, 25))
RECENT, OLD = "CVE-2026-1001", "CVE-2020-12001"

type Collect = Callable[..., CollectionResult]


@pytest.fixture
def files() -> EpssFiles:
    return EpssFiles()


@pytest.fixture
def collect(engine: Engine, files: EpssFiles) -> Collect:
    def run(**options: Any) -> CollectionResult:
        files.requested.clear()
        settings = EpssOptions(**{"backfill_days": 0} | options)
        return EpssCollector(engine, files, settings, clock=lambda: NOW).collect()

    return run


@pytest.fixture(autouse=True)
def records(session_factory: SessionFactory) -> None:
    published = {RECENT: NOW - timedelta(days=10), OLD: NOW - timedelta(days=2000)}
    with session_factory.begin() as session:
        for cve_id, published_at in published.items():
            session.add(
                CveRecordRow(
                    cve_id=cve_id,
                    rejected=False,
                    issuer="acme",
                    name="Flaw",
                    products="",
                    published_at=published_at,
                    updated_at=published_at,
                    scores=[],
                    weaknesses=[],
                    cwe_ids=[],
                    content_sha256=b"",
                    retrieved_at=NOW,
                )
            )


def changes(sessions: SessionFactory) -> list[tuple[str, date, float | None]]:
    with sessions() as session:
        rows = session.scalars(select(EpssChangeRow).order_by(EpssChangeRow.cve_id, EpssChangeRow.day))
        return [(row.cve_id, row.day, row.score) for row in rows]


def current(client: TestClient, cve_id: str) -> dict[str, Any] | None:
    score: dict[str, Any] | None = client.get(f"{URL}/{cve_id}").json()["epss"]
    return score


@pytest.mark.case("S4-01.2")
def test_same_file_twice_adds_nothing(
    client: TestClient, session_factory: SessionFactory, files: EpssFiles, collect: Collect
) -> None:
    files.publish(FIRST, {RECENT: 0.04753, OLD: 0.5})
    assert collect() is CollectionResult.SUCCEEDED
    saved = changes(session_factory)
    assert saved == [(OLD, FIRST, 0.5), (RECENT, FIRST, 0.04753)]
    assert collect() is CollectionResult.SUCCEEDED
    assert changes(session_factory) == saved
    assert files.requested == [CURRENT_URL]
    expected = {"score": 0.04753, "percentile": 0.023765, "day": "2026-12-21", "model_version": MODEL}
    assert current(client, RECENT) == expected
    listed = client.get(URL, params={"scope": "all"}).json()["items"]
    assert [item["epss"]["score"] for item in listed] == [0.04753, 0.5]


@pytest.mark.case("S4-01.7")
def test_a_run_without_a_new_day_does_not_read_the_scores(
    engine: Engine, files: EpssFiles, collect: Collect
) -> None:
    statements: list[str] = []

    @event.listens_for(engine, "before_cursor_execute")
    def _record(_connection: Any, _cursor: Any, statement: str, *_rest: Any) -> None:
        statements.append(statement)

    files.publish(FIRST, {RECENT: 0.04753})
    collect()
    assert any("FROM epss_blocks" in statement for statement in statements)
    statements.clear()
    assert collect() is CollectionResult.SUCCEEDED
    assert not any("FROM epss_blocks" in statement for statement in statements)


@pytest.mark.case("S4-01.3")
def test_missed_days_are_filled(
    client: TestClient, session_factory: SessionFactory, files: EpssFiles, collect: Collect
) -> None:
    files.publish(FIRST, {RECENT: 0.1})
    collect()
    files.publish(SECOND, {RECENT: 0.2, OLD: 0.5})
    files.publish(THIRD, {RECENT: 0.2, OLD: 0.5})
    files.publish(FOURTH, {OLD: 0.6})
    assert collect() is CollectionResult.SUCCEEDED
    assert changes(session_factory) == [
        (OLD, SECOND, 0.5),
        (OLD, FOURTH, 0.6),
        (RECENT, FIRST, 0.1),
        (RECENT, SECOND, 0.2),
        (RECENT, FOURTH, None),
    ]
    assert current(client, RECENT) is None


@pytest.mark.case("S4-01.5")
def test_day_that_was_never_published_is_skipped(
    session_factory: SessionFactory, files: EpssFiles, collect: Collect
) -> None:
    files.publish(FIRST, {RECENT: 0.1})
    files.publish(THIRD, {RECENT: 0.2})
    files.publish(FOURTH, {RECENT: 0.3})
    assert collect(backfill_days=3) is CollectionResult.SUCCEEDED
    assert file_url(SECOND) in files.requested
    with session_factory() as session:
        assert session.scalars(select(EpssDayRow.day).order_by(EpssDayRow.day)).all() == [
            FIRST,
            THIRD,
            FOURTH,
        ]


def test_interrupted_backfill_continues(
    session_factory: SessionFactory, files: EpssFiles, collect: Collect, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(epss_collection, "_DAYS_PER_BATCH", 1)
    monkeypatch.setattr(epss_collection, "_PARALLEL_FETCHES", 1)
    files.publish(FIRST, {RECENT: 0.1})
    files.publish(SECOND, {RECENT: 0.2})
    good = files.files[file_url(SECOND)]
    files.files[file_url(SECOND)] = b"broken"
    files.publish(THIRD, {RECENT: 0.3})
    assert collect(backfill_days=2) is CollectionResult.FAILED
    assert changes(session_factory) == [(RECENT, FIRST, 0.1)]
    files.files[file_url(SECOND)] = good
    assert collect(backfill_days=2) is CollectionResult.SUCCEEDED
    assert file_url(FIRST) not in files.requested
    assert [score for *_, score in changes(session_factory)] == [0.1, 0.2, 0.3]


@pytest.mark.case("S4-01.6")
def test_only_recent_and_exploited_cves_have_history(
    client: TestClient, session_factory: SessionFactory, files: EpssFiles, collect: Collect, kev: Kev
) -> None:
    window = {"history_window": timedelta(days=90)}
    files.publish(FIRST, {RECENT: 0.1, OLD: 0.5})
    collect(**window)
    assert changes(session_factory) == [(RECENT, FIRST, 0.1)]
    old = current(client, OLD)
    assert old is not None
    assert old["score"] == 0.5
    assert client.get(f"{URL}/{OLD}/epss").json() == []

    # CISA lists the old one. Its history starts, although its score did not change.
    kev.collect(catalogue([entries(1)[0] | {"cveID": OLD}]))
    files.publish(SECOND, {RECENT: 0.1, OLD: 0.5})
    collect(**window)
    assert changes(session_factory) == [(OLD, SECOND, 0.5), (RECENT, FIRST, 0.1)]

    # The recent one grows older than the window.
    collect(history_window=timedelta(days=5))
    assert changes(session_factory) == [(OLD, SECOND, 0.5)]


def test_full_database_stops_collection(
    session_factory: SessionFactory, files: EpssFiles, collect: Collect
) -> None:
    files.publish(FIRST, {RECENT: 0.1})
    assert collect(database_limit_mb=1) is CollectionResult.FAILED
    with session_factory() as session:
        assert session.scalars(select(SourceRun.error_code)).one() == "storage_limit"


@pytest.mark.case("S4-02.1")
def test_history_names_the_model_of_each_point(
    client: TestClient, files: EpssFiles, collect: Collect
) -> None:
    files.publish(FIRST, {OLD: 0.5}, model="v1")
    files.publish(SECOND, {OLD: 0.5, RECENT: 0.1}, model="v1")
    files.publish(THIRD, {OLD: 0.5, RECENT: 0.2}, model="v2")
    files.publish(FOURTH, {OLD: 0.5, RECENT: 0.2}, model="v2")
    collect(backfill_days=3)

    def history(cve_id: str) -> list[tuple[str, float, str]]:
        points = client.get(f"{URL}/{cve_id}/epss").json()
        return [(point["day"][-2:], point["score"], point["model_version"]) for point in points]

    # The model change adds a point although the score stayed the same.
    assert history(OLD) == [("21", 0.5, "v1"), ("23", 0.5, "v2"), ("24", 0.5, "v2")]
    assert history(RECENT) == [("22", 0.1, "v1"), ("23", 0.2, "v2"), ("24", 0.2, "v2")]
    assert client.get(f"{URL}/CVE-2026-9999/epss").status_code == 404


@pytest.mark.case("S4-03.2")
def test_signals_stay_separate(client: TestClient) -> None:
    schemas = client.get("/api/v1/openapi.json").json()["components"]["schemas"]
    signals = {"score", "epss", "kev"}
    other = {"cve_id", "name", "published_at", "rejected"}
    assert set(schemas["VulnerabilitySummary"]["properties"]) == signals | other | {"products"}
    assert set(schemas["VulnerabilityDetail"]["properties"]) == signals | other | {"record", "nvd"}
