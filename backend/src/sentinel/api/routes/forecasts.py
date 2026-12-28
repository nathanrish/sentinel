"""The weekly KEV forecast and its track record."""

import hashlib
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from sentinel.api.caching import shared_cache
from sentinel.api.dependencies import SessionDep, SnapshotsDep
from sentinel.api.errors import Problem
from sentinel.forecasting import models
from sentinel.forecasting.baseline import MODEL_VERSION
from sentinel.forecasting.calibration import CHECKED_WEEKS, LOWEST_COVERAGE, CalibrationStatus
from sentinel.forecasting.domain import WEEK, CountDistribution, week_start
from sentinel.forecasting.queries import calibration, latest_withheld, list_forecasts, track_record
from sentinel.forecasting.replay import reproduce
from sentinel.ingestion.adapters.kev import parse_kev
from sentinel.provenance.models import Source, SourceRun
from sentinel.provenance.snapshots import SnapshotIntegrityError, SnapshotStore

router = APIRouter(prefix="/forecasts", tags=["forecasts"], dependencies=[Depends(shared_cache())])

# Fewer scored forecasts than this say little about how good the model is.
SMALL_SAMPLE = 10
_SHOWN_SHARE = 0.999


class Outcome(BaseModel):
    count: int
    absolute_error: float
    # Negative log probability of the count. Lower is better.
    log_score: float
    within_interval: bool
    scored_at: datetime
    snapshot_sha256: str | None


class Correction(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    recorded_at: datetime
    explanation: str


class Forecast(BaseModel):
    id: UUID
    week_start: date
    week_end: date
    model_version: str
    issued_at: datetime
    data_cutoff: datetime
    expected: float
    interval_level: float
    lower: int
    upper: int
    # The probability of 0, 1, 2 and so on additions, up to a share of 99.9%.
    distribution: list[float]
    outcome: Outcome | None
    corrections: list[Correction]


class Withheld(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    recorded_at: datetime
    reason: str


class TrackRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    scored: int
    log_score: float | None
    mean_absolute_error: float | None
    coverage: float | None
    small_sample: bool


class CalibrationBin(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    # Shares of the forecast distribution. 0 to 0.2 means that the count was among the lowest fifth.
    lower: float
    upper: float
    weeks: int


class Calibration(BaseModel):
    """Whether the forecasts say as much as they claim. A good forecast fills the bins evenly."""

    status: CalibrationStatus
    # Of the newest weeks, up to the number needed.
    weeks: int
    weeks_needed: int
    coverage: float | None
    lowest_coverage: float
    # Every scored week.
    bins: list[CalibrationBin]


class ForecastOverview(BaseModel):
    next_week_start: date
    next: Forecast | None
    # Why there is no forecast for next week, if one was due.
    withheld: Withheld | None
    track_record: TrackRecord
    calibration: Calibration
    earlier: list[Forecast]


def as_shown(row: models.Forecast, known_at: datetime | None = None) -> Forecast:
    """The forecast, with only the outcome and the corrections that were known at that moment."""
    outcome = row.outcome
    corrections = row.corrections
    if known_at is not None:
        outcome = outcome if outcome and outcome.scored_at <= known_at else None
        corrections = [item for item in corrections if item.recorded_at <= known_at]
    return Forecast(
        id=row.id,
        week_start=row.week_start,
        week_end=row.week_start + timedelta(days=6),
        model_version=row.model_version,
        issued_at=row.issued_at,
        data_cutoff=row.data_cutoff,
        expected=row.mean,
        interval_level=row.interval_level,
        lower=row.lower,
        upper=row.upper,
        distribution=CountDistribution(row.mean, row.variance).probabilities(_SHOWN_SHARE),
        outcome=outcome
        and Outcome(
            count=outcome.count,
            absolute_error=outcome.absolute_error,
            log_score=outcome.log_score,
            within_interval=outcome.within_interval,
            scored_at=outcome.scored_at,
            snapshot_sha256=outcome.run.snapshot_sha256,
        ),
        corrections=[Correction.model_validate(item) for item in corrections],
    )


@router.get("/kev-weekly")
def get_kev_weekly(session: SessionDep, limit: Annotated[int, Query(ge=1, le=200)] = 52) -> ForecastOverview:
    """How many CVEs CISA will add to KEV next week, and how earlier forecasts did."""
    next_week = week_start(datetime.now(UTC).date()) + WEEK
    forecasts = [as_shown(row) for row in list_forecasts(session, MODEL_VERSION, limit)]
    upcoming = next((item for item in forecasts if item.week_start == next_week), None)
    withheld = None if upcoming else latest_withheld(session, MODEL_VERSION, next_week)
    record = track_record(session, MODEL_VERSION)
    checked = calibration(session, MODEL_VERSION)
    return ForecastOverview(
        next_week_start=next_week,
        next=upcoming,
        withheld=withheld and Withheld.model_validate(withheld),
        track_record=TrackRecord(
            scored=record.scored,
            log_score=record.log_score,
            mean_absolute_error=record.mean_absolute_error,
            coverage=record.coverage,
            small_sample=record.scored < SMALL_SAMPLE,
        ),
        calibration=Calibration(
            status=checked.status,
            weeks=checked.weeks,
            weeks_needed=CHECKED_WEEKS,
            coverage=checked.coverage,
            lowest_coverage=LOWEST_COVERAGE,
            bins=[CalibrationBin.model_validate(item) for item in checked.bins],
        ),
        earlier=[item for item in forecasts if item is not upcoming],
    )


class ForecastEvidence(BaseModel):
    source_name: str
    source_url: str
    licence: str
    retrieved_at: datetime | None
    source_version: str | None
    # Of the file as it was fetched. `sha256sum` of the download gives the same.
    snapshot_sha256: str
    size_bytes: int
    # Whether the file gives the very counts that the forecast was made from.
    same_data: bool
    # Whether the model gives the same forecast again. Null if the model has changed since.
    same_forecast: bool | None


_EVIDENCE_PROBLEMS: dict[int | str, dict[str, Any]] = {404: {"model": Problem}, 409: {"model": Problem}}


@router.get("/{forecast_id}/evidence", responses=_EVIDENCE_PROBLEMS)
def get_forecast_evidence(
    session: SessionDep, snapshots: SnapshotsDep, forecast_id: UUID
) -> ForecastEvidence:
    """The file that a forecast was made from, and whether it still gives the same forecast."""
    forecast, run, content = _evidence(session, snapshots, forecast_id)
    source = session.get_one(Source, run.source_id)
    listed_on = [record.value.date_added for record in parse_kev(content).records]
    again = reproduce(forecast, listed_on)
    return ForecastEvidence(
        source_name=source.name,
        source_url=source.homepage_url,
        licence=source.licence,
        retrieved_at=run.retrieved_at,
        source_version=run.source_version,
        snapshot_sha256=hashlib.sha256(content).hexdigest(),
        size_bytes=len(content),
        same_data=again.same_data,
        same_forecast=again.same_forecast,
    )


@router.get(
    "/{forecast_id}/evidence/file",
    responses={**_EVIDENCE_PROBLEMS, 200: {"content": {"application/json": {}}}},
    response_class=Response,
)
def download_forecast_evidence(session: SessionDep, snapshots: SnapshotsDep, forecast_id: UUID) -> Response:
    """The file itself, byte for byte as it was fetched."""
    _, run, content = _evidence(session, snapshots, forecast_id)
    name = f"{run.source_id}-{run.snapshot_sha256}.json"
    return Response(
        content,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


def _evidence(
    session: Session, snapshots: SnapshotStore, forecast_id: UUID
) -> tuple[models.Forecast, SourceRun, bytes]:
    forecast = session.get(models.Forecast, forecast_id)
    if forecast is None:
        raise HTTPException(404, "There is no such forecast.")
    run = session.get_one(SourceRun, forecast.run_id)
    if run.snapshot_sha256 is None:
        raise HTTPException(404, "The file behind this forecast was not kept.")
    try:
        return forecast, run, snapshots.get(run.snapshot_sha256)
    except FileNotFoundError as error:
        raise HTTPException(404, "The file behind this forecast was not kept.") from error
    except SnapshotIntegrityError as error:
        raise HTTPException(409, "The stored file is not the one that was fetched.") from error
