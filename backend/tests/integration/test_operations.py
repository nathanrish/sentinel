"""What an operator relies on: alerts, measured runs and the integrity check."""

import json
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from tests.integration.conftest import Kev
from tests.kev_data import catalogue, entries

from sentinel.ingestion.domain import FetchError
from sentinel.platform.config import Settings, get_settings
from sentinel.platform.db import SessionFactory
from sentinel.platform.logging import configure_logging
from sentinel.provenance.integrity import check_integrity
from sentinel.provenance.models import SourceRun
from sentinel.worker.cli import main

ALERTS = "/api/v1/alerts"


def finished(sessions: SessionFactory, moment: datetime) -> None:
    with sessions.begin() as session:
        session.execute(update(SourceRun).values(finished_at=moment))


@pytest.mark.case("S6-01.2")
def test_missed_runs_raise_an_alert(
    client: TestClient, kev: Kev, session_factory: SessionFactory, settings: Settings
) -> None:
    kev.collect(catalogue(entries(3)))
    now = datetime.now(UTC)
    finished(session_factory, now - settings.kev_stale_after + timedelta(minutes=1))
    assert client.get(ALERTS).json() == []
    finished(session_factory, now - settings.kev_stale_after - timedelta(minutes=1))
    (alert,) = client.get(ALERTS).json()
    assert (alert["source_id"], alert["condition"], alert["error_summary"]) == ("cisa-kev", "stale", None)


@pytest.mark.case("S6-01.2")
def test_failed_run_raises_an_alert(client: TestClient, kev: Kev, session_factory: SessionFactory) -> None:
    kev.collect(FetchError("The source answered HTTP 503."))
    assert client.get(ALERTS).json()[0]["condition"] == "never_collected"
    kev.collect(catalogue(entries(3)))
    kev.collect(FetchError("The source answered HTTP 503."))
    finished(session_factory, datetime.now(UTC))
    (alert,) = client.get(ALERTS).json()
    assert (alert["condition"], alert["error_summary"]) == ("failing", "The source answered HTTP 503.")


@pytest.mark.case("S6-01.2")
def test_command_exits_with_1_when_there_is_an_alert(
    monkeypatch: pytest.MonkeyPatch, kev: Kev, settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("SENTINEL_DATABASE_URL", settings.database_url.get_secret_value())
    get_settings.cache_clear()
    try:
        assert main(["alerts"]) == 0
        kev.collect(FetchError("The source answered HTTP 503."))
        capsys.readouterr()
        assert main(["alerts"]) == 1
        assert "cisa-kev: never_collected, last success: never." in capsys.readouterr().out
    finally:
        get_settings.cache_clear()


@pytest.mark.case("S6-04.1")
@pytest.mark.parametrize("failing", [False, True])
def test_collection_is_measured(kev: Kev, capsys: pytest.CaptureFixture[str], failing: bool) -> None:
    configure_logging("INFO")
    kev.collect(FetchError("Down.") if failing else catalogue(entries(3)))
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    ended = lines[-1]
    assert ended["result"] == ("failed" if failing else "succeeded")
    assert ended["duration_s"] >= 0
    assert {line["run_id"] for line in lines} == {ended["run_id"]}


@pytest.mark.case("S6-02.2")
def test_integrity_check_finds_missing_and_damaged_snapshots(
    kev: Kev, session_factory: SessionFactory, settings: Settings
) -> None:
    records = 3
    kev.collect(catalogue(entries(3)))
    report = check_integrity(session_factory, kev.snapshots)
    assert (report.snapshots, report.raw_records, report.problems) == (1, records, ())

    (file,) = settings.snapshot_dir.rglob("*.gz")
    file.write_bytes(b"damaged")
    problems = check_integrity(session_factory, kev.snapshots).problems
    assert "does not match its digest" in problems[0]
    assert len(problems) == 1 + records
    file.unlink()
    assert "is missing" in check_integrity(session_factory, kev.snapshots).problems[0]
