import math
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from tests.integration.conftest import Kev
from tests.kev_data import catalogue, entries

from sentinel.forecasting.backtest import score
from sentinel.forecasting.baseline import MODEL_VERSION
from sentinel.forecasting.domain import WEEK, CountDistribution, start_of, week_start
from sentinel.forecasting.models import Forecast, ForecastCorrection, ForecastOutcome, WithheldForecast
from sentinel.platform.db import SessionFactory
from sentinel.provenance.models import SourceRun

PATH = "/api/v1/forecasts/kev-weekly"
NEXT_WEEK = week_start(datetime.now(UTC).date()) + WEEK


def add_forecast(sessions: SessionFactory, week: date, count: int | None = None) -> UUID:
    issued_at = start_of(week) - timedelta(days=3)
    with sessions.begin() as session:
        run_id = session.query(SourceRun).first().id  # type: ignore[union-attr]
        forecast = Forecast(
            week_start=week,
            model_version=MODEL_VERSION,
            issued_at=issued_at,
            data_cutoff=issued_at,
            run_id=run_id,
            dataset_sha256="a" * 64,
            mean=7.5,
            variance=20,
            interval_level=0.8,
            lower=2,
            upper=13,
        )
        session.add(forecast)
        session.flush()
        if count is not None:
            result = score(CountDistribution(7.5, 20), count)
            session.add(
                ForecastOutcome(
                    forecast_id=forecast.id,
                    run_id=run_id,
                    scored_at=start_of(week + WEEK),
                    count=count,
                    log_score=result.log_score,
                    absolute_error=result.absolute_error,
                    within_interval=result.within_interval,
                )
            )
        return forecast.id


def test_overview_shows_next_week_and_the_track_record(
    client: TestClient, session_factory: SessionFactory, kev: Kev
) -> None:
    kev.collect(catalogue(entries(2)))
    add_forecast(session_factory, NEXT_WEEK - 3 * WEEK, count=8)
    corrected = add_forecast(session_factory, NEXT_WEEK - 2 * WEEK, count=30)
    add_forecast(session_factory, NEXT_WEEK)
    with session_factory.begin() as session:
        session.add(
            ForecastCorrection(forecast_id=corrected, recorded_at=datetime.now(UTC), explanation="A note.")
        )

    body = client.get(PATH).json()
    assert body["next"]["week_start"] == body["next_week_start"] == NEXT_WEEK.isoformat()
    assert body["next"]["week_end"] == (NEXT_WEEK + timedelta(days=6)).isoformat()
    assert body["next"]["outcome"] is None
    newest, oldest = body["earlier"]
    assert (newest["outcome"]["count"], newest["outcome"]["within_interval"]) == (30, False)
    assert len(newest["outcome"]["snapshot_sha256"]) == 64
    assert [item["explanation"] for item in newest["corrections"]] == ["A note."]
    assert oldest["outcome"]["within_interval"] is True
    record = body["track_record"]
    assert (record["scored"], record["coverage"], record["mean_absolute_error"]) == (2, 0.5, 11.5)
    assert record["small_sample"] is True


def add_weeks(sessions: SessionFactory, within: int, outside: int) -> None:
    for week, count in enumerate([8] * within + [30] * outside, start=1):
        add_forecast(sessions, NEXT_WEEK - (week + 1) * WEEK, count)


@pytest.mark.case("P5-01.1")
def test_forecast_with_low_coverage_is_degraded(
    client: TestClient, session_factory: SessionFactory, kev: Kev
) -> None:
    kev.collect(catalogue(entries(2)))
    # 18 of 26 is 69%. The older weeks were good, and no longer count.
    add_weeks(session_factory, within=18, outside=8)
    for week in range(30, 35):
        add_forecast(session_factory, NEXT_WEEK - week * WEEK, count=8)

    calibration = client.get(PATH).json()["calibration"]
    assert (calibration["status"], calibration["weeks"]) == ("degraded", 26)
    assert calibration["coverage"] == pytest.approx(18 / 26)
    assert calibration["lowest_coverage"] == 0.7
    assert [item["weeks"] for item in calibration["bins"]] == [0, 0, 0, 23, 8]


@pytest.mark.case("P5-01.3")
@pytest.mark.parametrize(
    ("within", "outside", "status"), [(0, 25, "too few weeks"), (19, 7, "good"), (26, 0, "good")]
)
def test_forecast_is_not_degraded_without_evidence(
    *, client: TestClient, session_factory: SessionFactory, kev: Kev, within: int, outside: int, status: str
) -> None:
    kev.collect(catalogue(entries(2)))
    add_weeks(session_factory, within, outside)

    calibration = client.get(PATH).json()["calibration"]
    assert (calibration["status"], calibration["weeks"]) == (status, within + outside)
    assert calibration["weeks_needed"] == 26


def test_overview_says_why_there_is_no_forecast(client: TestClient, session_factory: SessionFactory) -> None:
    with session_factory.begin() as session:
        session.add(
            WithheldForecast(
                week_start=NEXT_WEEK,
                model_version=MODEL_VERSION,
                recorded_at=datetime.now(UTC),
                reason_code="stale_source",
                reason="KEV is old.",
            )
        )
    body = client.get(PATH).json()
    assert (body["next"], body["earlier"]) == (None, [])
    assert body["withheld"]["reason"] == "KEV is old."
    assert body["track_record"] == {
        "scored": 0,
        "log_score": None,
        "mean_absolute_error": None,
        "coverage": None,
        "small_sample": True,
    }
    assert body["calibration"]["status"] == "too few weeks"
    assert body["calibration"]["coverage"] is None


@pytest.mark.case("S7-05.3")
def test_forecast_includes_its_distribution(
    client: TestClient, session_factory: SessionFactory, kev: Kev
) -> None:
    kev.collect(catalogue(entries(2)))
    add_forecast(session_factory, NEXT_WEEK)
    forecast = client.get(PATH).json()["next"]
    shares = forecast["distribution"]
    assert 0.999 <= sum(shares) < 1
    assert shares[8] == pytest.approx(math.exp(CountDistribution(7.5, 20).log_probability(8)))
    assert sum(shares[forecast["lower"] : forecast["upper"] + 1]) >= forecast["interval_level"]
