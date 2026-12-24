from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from tests.integration.conftest import Kev
from tests.kev_data import catalogue, entries, recorded_catalogue

from sentinel.forecasting.dataset import count_weeks
from sentinel.forecasting.models import Forecast, ForecastCorrection, ForecastOutcome, WithheldForecast
from sentinel.forecasting.service import ForecastService
from sentinel.ingestion.domain import FetchError
from sentinel.intelligence.queries import list_kev_dates_as_of
from sentinel.platform.db import SessionFactory
from sentinel.provenance.models import SourceRun

# The recorded catalogue is collected on Wednesday 23 December 2026 at 19:00.
TARGET = date(2026, 12, 28)
AFTER_TARGET = datetime(2027, 1, 4, 5, tzinfo=UTC)
ALL_ENTRIES = 5000


@pytest.fixture
def forecasts(session_factory: SessionFactory, kev: Kev) -> ForecastService:
    return ForecastService(session_factory, timedelta(hours=24), clock=lambda: kev.now)


@pytest.fixture
def issued(session_factory: SessionFactory, kev: Kev, forecasts: ForecastService) -> Forecast:
    kev.collect(recorded_catalogue())
    forecasts.update()
    with session_factory() as session:
        return session.scalars(select(Forecast)).one()


def rows[T](session_factory: SessionFactory, model: type[T]) -> list[T]:
    with session_factory() as session:
        return list(session.scalars(select(model)))


@pytest.mark.case("S2-01.2")
def test_records_retrieved_after_the_cutoff_are_excluded(session_factory: SessionFactory, kev: Kev) -> None:
    first, second, third = entries(3)
    kev.collect(catalogue([first, second]))
    cutoff = kev.now
    kev.collect(catalogue([first | {"dateAdded": "2025-02-03"}, second, third]))
    with session_factory() as session:
        before = list_kev_dates_as_of(session, cutoff)
        after = list_kev_dates_as_of(session, kev.now)
    assert sorted(before) == sorted(date.fromisoformat(item["dateAdded"]) for item in (first, second))
    assert len(after) == 3
    assert date(2025, 2, 3) in after


def test_removed_entries_are_not_counted(session_factory: SessionFactory, kev: Kev) -> None:
    kev.collect(catalogue(entries(20)))
    kev.collect(catalogue(entries(19)))
    with session_factory() as session:
        assert len(list_kev_dates_as_of(session, kev.now)) == 19


@pytest.mark.case("S2-01.4")
def test_dataset_is_reproducible(session_factory: SessionFactory, kev: Kev) -> None:
    kev.collect(recorded_catalogue())
    cutoff = kev.now

    def build() -> str:
        with session_factory() as session:
            return count_weeks(list_kev_dates_as_of(session, cutoff), cutoff.date()).sha256

    first = build()
    kev.collect(catalogue(entries(ALL_ENTRIES)[1:], released="2026-12-24"))
    assert build() == first
    assert first.startswith("a2c3cfd9150e")  # The dataset of the published backtest.


@pytest.mark.usefixtures("issued")
def test_forecast_is_issued_for_next_week(session_factory: SessionFactory, kev: Kev) -> None:
    (forecast,) = rows(session_factory, Forecast)
    assert (forecast.week_start, forecast.issued_at, forecast.data_cutoff) == (TARGET, kev.now, kev.now)
    assert forecast.lower < forecast.mean < forecast.upper
    assert forecast.dataset_sha256.startswith("a2c3cfd9150e")


@pytest.mark.case("S2-04.1")
@pytest.mark.parametrize("statement", ["UPDATE {} SET {}", "DELETE FROM {}", "TRUNCATE {} CASCADE"])
@pytest.mark.parametrize(
    ("table", "change"),
    [
        ("forecasts", "mean = 1"),
        ("forecast_outcomes", "count = 1"),
        ("forecast_corrections", "explanation = 'x'"),
        ("withheld_forecasts", "reason = 'x'"),
    ],
)
def test_ledger_cannot_change(
    session_factory: SessionFactory, issued: Forecast, table: str, change: str, statement: str
) -> None:
    with session_factory() as session:
        assert session.get(Forecast, issued.id)
        with pytest.raises(DBAPIError, match="append-only"):
            session.execute(text(statement.format(table, change)))


@pytest.mark.case("S2-04.2")
def test_a_week_that_has_started_cannot_be_forecast(
    session_factory: SessionFactory, kev: Kev, forecasts: ForecastService
) -> None:
    kev.collect(recorded_catalogue())
    kev.now = datetime(2026, 12, 28, tzinfo=UTC)
    with pytest.raises(ValueError, match="has started"):
        forecasts.issue(TARGET)
    assert rows(session_factory, Forecast) == []


@pytest.mark.case("S2-04.2")
def test_database_refuses_a_late_forecast(session_factory: SessionFactory, issued: Forecast) -> None:
    columns = {column.name: getattr(issued, column.name) for column in Forecast.__table__.columns}
    late = columns | {"id": issued.run_id, "week_start": date(2026, 12, 21)}
    with session_factory() as session:
        session.add(Forecast(**late))
        with pytest.raises(IntegrityError, match="issued_before_week"):
            session.flush()


@pytest.mark.case("S2-04.3")
def test_a_forecast_is_issued_once(
    session_factory: SessionFactory, kev: Kev, forecasts: ForecastService, issued: Forecast
) -> None:
    kev.collect(catalogue(entries(ALL_ENTRIES)[5:], released="2026-12-24"))
    forecasts.update()
    kev.now += timedelta(days=2)  # Stale data no longer matters, because the forecast exists.
    forecasts.update()
    (stored,) = rows(session_factory, Forecast)
    assert (stored.id, stored.issued_at, stored.mean) == (issued.id, issued.issued_at, issued.mean)
    assert rows(session_factory, WithheldForecast) == []


@pytest.mark.case("S2-04.4")
def test_stale_data_withholds_the_forecast(
    session_factory: SessionFactory, kev: Kev, forecasts: ForecastService
) -> None:
    kev.collect(recorded_catalogue())
    kev.now += timedelta(hours=25)
    forecasts.update()
    forecasts.update()
    assert rows(session_factory, Forecast) == []
    (withheld,) = rows(session_factory, WithheldForecast)
    assert (withheld.week_start, withheld.reason_code) == (TARGET, "stale_source")
    assert withheld.reason == "The last complete collection of KEV was on 23 December 2026 at 19:00 UTC."


@pytest.mark.case("S2-04.4")
def test_missing_data_withholds_the_forecast(
    session_factory: SessionFactory, kev: Kev, forecasts: ForecastService
) -> None:
    kev.collect(FetchError("The source answered HTTP 404."))
    forecasts.update()
    (withheld,) = rows(session_factory, WithheldForecast)
    assert withheld.reason == "KEV has never been collected completely."


def test_a_collection_with_rejected_records_is_not_used(
    session_factory: SessionFactory, kev: Kev, forecasts: ForecastService
) -> None:
    every = entries(ALL_ENTRIES)
    kev.collect(catalogue([every[0] | {"dateAdded": "soon"}, *every[1:]]))
    assert rows(session_factory, SourceRun)[0].records_rejected == 1
    forecasts.update()
    assert rows(session_factory, Forecast) == []


def test_forecast_waits_for_a_collection_from_this_week(
    session_factory: SessionFactory, kev: Kev, forecasts: ForecastService
) -> None:
    kev.now = datetime(2026, 12, 27, 22, tzinfo=UTC)
    kev.collect(recorded_catalogue())
    kev.now += timedelta(hours=2)  # Monday. Last week was not over at the last collection.
    forecasts.update()
    assert rows(session_factory, Forecast) == rows(session_factory, WithheldForecast) == []
    kev.collect(recorded_catalogue())
    forecasts.update()
    assert rows(session_factory, Forecast)[0].week_start == date(2027, 1, 4)


@pytest.mark.case("S2-04.5")
def test_a_correction_leaves_the_original(
    session_factory: SessionFactory, forecasts: ForecastService, issued: Forecast
) -> None:
    forecasts.correct(issued.id, "The catalogue held duplicates.")
    (stored,) = rows(session_factory, Forecast)
    assert (stored.mean, stored.issued_at) == (issued.mean, issued.issued_at)
    (correction,) = rows(session_factory, ForecastCorrection)
    assert (correction.forecast_id, correction.explanation) == (issued.id, "The catalogue held duplicates.")
    with pytest.raises(LookupError, match="There is no forecast"):
        forecasts.correct(issued.run_id, "Unknown forecast.")
    with pytest.raises(ValueError, match="needs an explanation"):
        forecasts.correct(issued.id, " ")


@pytest.mark.case("S2-05.1")
def test_a_finished_week_is_scored_once(
    session_factory: SessionFactory, kev: Kev, forecasts: ForecastService, issued: Forecast
) -> None:
    every = entries(ALL_ENTRIES)
    first, last = "2026-12-28", "2027-01-03"
    new = [
        every[0] | {"cveID": f"CVE-2026-90000{n}", "dateAdded": day} for n, day in enumerate([first, last])
    ]
    kev.now = AFTER_TARGET
    kev.collect(catalogue([*every, *new], released="2027-01-04"))
    evidence = kev.now
    forecasts.update()
    kev.collect(catalogue([*every, new[0]], released="2027-01-05"))
    forecasts.update()

    (outcome,) = rows(session_factory, ForecastOutcome)
    assert (outcome.forecast_id, outcome.count, outcome.scored_at) == (issued.id, 2, evidence)
    assert outcome.absolute_error == pytest.approx(issued.mean - 2)
    assert outcome.within_interval == (issued.lower <= 2)
    with session_factory() as session:
        run = session.get_one(SourceRun, outcome.run_id)
        assert (run.retrieved_at, bool(run.snapshot_sha256)) == (evidence, True)


@pytest.mark.case("S2-05.2")
@pytest.mark.usefixtures("issued")
def test_outcome_waits_for_a_later_collection(
    session_factory: SessionFactory, kev: Kev, forecasts: ForecastService
) -> None:
    kev.now = datetime(2027, 1, 3, 22, tzinfo=UTC)
    kev.collect(catalogue(entries(ALL_ENTRIES), released="2027-01-03"))
    kev.now = AFTER_TARGET
    kev.collect(FetchError("The source answered HTTP 404."))
    forecasts.score_finished()
    assert rows(session_factory, ForecastOutcome) == []
