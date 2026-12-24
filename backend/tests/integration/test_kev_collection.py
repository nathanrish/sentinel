import pytest
from sqlalchemy import func, select, text
from tests.integration.conftest import Kev
from tests.kev_data import catalogue, entries

from sentinel.ingestion import kev_changes
from sentinel.ingestion.service import CollectionResult
from sentinel.intelligence.models import KevEntryRow
from sentinel.platform.db import SessionFactory
from sentinel.provenance.models import Entity, Event, Evidence, RawRecord, SourceRun

OK, FAILED = CollectionResult.SUCCEEDED, CollectionResult.FAILED


@pytest.fixture
def count(session_factory: SessionFactory):
    def count_rows(model: type) -> int:
        with session_factory() as session:
            return session.scalar(select(func.count()).select_from(model)) or 0

    return count_rows


@pytest.fixture
def events(session_factory: SessionFactory):
    def events_of(cve_id: str) -> list[str]:
        with session_factory() as session:
            return list(
                session.scalars(
                    select(Event.event_type)
                    .join(Entity)
                    .where(Entity.key == cve_id)
                    .order_by(Event.observed_at)
                )
            )

    return events_of


@pytest.fixture
def last_run(session_factory: SessionFactory):
    def newest() -> SourceRun:
        with session_factory() as session:
            return session.scalars(select(SourceRun).order_by(SourceRun.started_at.desc()).limit(1)).one()

    return newest


@pytest.mark.case("S1-03.1")
def test_first_collection_stores_each_entry_with_evidence(kev: Kev, count, last_run) -> None:
    content = catalogue(entries(5))
    assert kev.collect(content) is OK

    assert [count(model) for model in (RawRecord, Event, Evidence, KevEntryRow)] == [5, 5, 5, 5]
    run = last_run()
    assert (run.status, run.records_seen, run.records_added) == ("succeeded", 5, 5)
    assert run.source_version == "2026.12.23"
    assert kev.snapshots.get(run.snapshot_sha256) == content


@pytest.mark.case("S1-03.2")
def test_repeated_collection_adds_only_a_run(kev: Kev, count, last_run) -> None:
    kev.collect(catalogue(entries(5)))
    assert kev.collect(catalogue(entries(5))) is OK

    assert [count(model) for model in (RawRecord, Event, Evidence, KevEntryRow)] == [5, 5, 5, 5]
    assert count(SourceRun) == 2
    run = last_run()
    assert (run.records_added, run.records_changed, run.records_removed) == (0, 0, 0)


@pytest.mark.case("S1-03.3")
def test_changed_entry_keeps_its_history(kev: Kev, session_factory, events, count) -> None:
    kev.collect(catalogue(entries(3)))
    changed = entries(3)
    changed[0]["product"] = "Renamed"
    assert kev.collect(catalogue(changed)) is OK

    cve_id = changed[0]["cveID"]
    assert events(cve_id) == ["kev_listed", "kev_amended"]
    with session_factory() as session:
        products = session.scalars(
            select(RawRecord.payload["product"].astext)
            .where(RawRecord.record_id == cve_id)
            .order_by(RawRecord.id)
        ).all()
        assert products == ["CatDV", "Renamed"]
        assert session.get_one(KevEntryRow, cve_id).product == "Renamed"

    # Returning to the first content is another event, but its record is already stored.
    kev.collect(catalogue(entries(3)))
    assert events(cve_id) == ["kev_listed", "kev_amended", "kev_amended"]
    assert count(RawRecord) == 4


@pytest.mark.case("S1-03.4", "S1-03.8")
def test_entry_that_leaves_and_returns(kev: Kev, session_factory, events) -> None:
    kev.collect(catalogue(entries(20)))
    cve_id = entries(1)[0]["cveID"]

    assert kev.collect(catalogue(entries(20)[1:])) is OK
    with session_factory() as session:
        assert session.get_one(KevEntryRow, cve_id).removed_at == kev.now

    assert kev.collect(catalogue(entries(20))) is OK
    with session_factory() as session:
        assert session.get_one(KevEntryRow, cve_id).removed_at is None
    assert events(cve_id) == ["kev_listed", "kev_removed", "kev_listed"]


@pytest.mark.case("S1-03.5")
def test_large_loss_is_treated_as_a_broken_feed(kev: Kev, session_factory, last_run) -> None:
    kev.collect(catalogue(entries(20)))
    assert kev.collect(catalogue(entries(17))) is FAILED

    assert last_run().error_code == "suspicious_change"
    with session_factory() as session:
        removed = select(func.count()).select_from(KevEntryRow).where(KevEntryRow.removed_at.is_not(None))
        assert session.scalar(removed) == 0


@pytest.mark.case("S1-03.5")
def test_rejected_entry_is_not_mistaken_for_a_removed_one(kev: Kev, events, last_run) -> None:
    kev.collect(catalogue(entries(20)))
    damaged = entries(20)
    damaged[0]["dateAdded"] = "soon"
    assert kev.collect(catalogue(damaged)) is OK

    assert last_run().records_rejected == 1
    assert events(damaged[0]["cveID"]) == ["kev_listed"]


@pytest.mark.case("S1-03.6")
def test_failure_part_way_saves_nothing(kev: Kev, count, last_run, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_: object) -> None:
        raise RuntimeError("disk full")

    monkeypatch.setattr(kev_changes._KevWriter, "_record_event", fail)
    with pytest.raises(RuntimeError, match="disk full"):
        kev.collect(catalogue(entries(5)))

    assert [count(model) for model in (RawRecord, Entity, Event, KevEntryRow)] == [0, 0, 0, 0]
    run = last_run()
    assert (run.status, run.error_code) == ("failed", "internal_error")
    assert "disk full" not in run.error_summary


@pytest.mark.case("S1-03.6")
def test_interrupted_run_is_closed_by_the_next_one(kev: Kev, engine, session_factory) -> None:
    kev.collect(catalogue(entries(1)))
    with engine.begin() as connection:
        connection.execute(text("UPDATE source_runs SET status = 'running', finished_at = NULL"))
    kev.collect(catalogue(entries(1)))
    with session_factory() as session:
        runs = session.scalars(select(SourceRun).order_by(SourceRun.started_at)).all()
    assert [(run.status, run.error_code) for run in runs] == [("failed", "interrupted"), ("succeeded", None)]


@pytest.mark.case("S1-03.7")
def test_second_collection_at_the_same_time_is_skipped(kev: Kev, count) -> None:
    nested: list[CollectionResult] = []

    def collect_again() -> None:
        kev.fetcher.during_fetch = lambda: None
        nested.append(kev.collect(catalogue(entries(1))))

    kev.fetcher.during_fetch = collect_again
    assert kev.collect(catalogue(entries(1))) is OK
    assert nested == [CollectionResult.SKIPPED]
    assert count(SourceRun) == 1


@pytest.mark.case("S1-03.9")
def test_older_catalogue_is_refused(kev: Kev, count, last_run) -> None:
    kev.collect(catalogue(entries(3), released="2026-12-23"))
    assert kev.collect(catalogue(entries(4), released="2026-12-22")) is FAILED
    assert last_run().error_code == "outdated_payload"
    assert count(KevEntryRow) == 3
