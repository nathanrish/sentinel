"""What SENTINEL knew and had forecast at an earlier moment (ADR-044)."""

from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AwareDatetime, BaseModel

from sentinel.api.caching import shared_cache
from sentinel.api.dependencies import SessionDep
from sentinel.api.routes.forecasts import Forecast, as_shown
from sentinel.forecasting.dataset import count_weeks
from sentinel.forecasting.domain import WEEK
from sentinel.forecasting.replay import forecasts_as_of, withheld_as_of
from sentinel.intelligence.queries import list_kev_dates_as_of
from sentinel.provenance.queries import successful_runs_as_of

router = APIRouter(prefix="/replay", tags=["replay"], dependencies=[Depends(shared_cache())])

_SHOWN_WEEKS = 26


class KnownSource(BaseModel):
    id: str
    name: str
    # The collection that was the newest at that moment.
    retrieved_at: datetime | None
    source_version: str | None
    snapshot_sha256: str | None


class WeeklyCount(BaseModel):
    week_start: date
    count: int


class WithheldWeek(BaseModel):
    week_start: date
    model_version: str
    recorded_at: datetime
    reason: str


class Replay(BaseModel):
    at: datetime
    # Only sources that had been collected by then.
    sources: list[KnownSource]
    kev_entries: int
    # Complete weeks, as KEV showed them then. The oldest first.
    kev_weeks: list[WeeklyCount]
    # The newest first. An outcome or a correction from later is left out.
    forecasts: list[Forecast]
    withheld: list[WithheldWeek]


@router.get("")
def get_replay(session: SessionDep, at: Annotated[AwareDatetime, Query()]) -> Replay:
    """Everything here was known to SENTINEL at the given moment, and nothing from later."""
    if at > datetime.now(UTC):
        raise HTTPException(422, "That moment is still to come.")
    listed_on = list_kev_dates_as_of(session, at)
    weeks = count_weeks(listed_on, at.astimezone(UTC).date())
    numbered = list(enumerate(weeks.counts if listed_on else ()))[-_SHOWN_WEEKS:]
    return Replay(
        at=at,
        sources=[
            KnownSource(
                id=source.id,
                name=source.name,
                retrieved_at=run.retrieved_at,
                source_version=run.source_version,
                snapshot_sha256=run.snapshot_sha256,
            )
            for source, run in successful_runs_as_of(session, at)
        ],
        kev_entries=len(listed_on),
        kev_weeks=[
            WeeklyCount(week_start=weeks.first_week + number * WEEK, count=count)
            for number, count in numbered
        ],
        forecasts=[as_shown(row, at) for row in forecasts_as_of(session, at)],
        withheld=[
            WithheldWeek(
                week_start=row.week_start,
                model_version=row.model_version,
                recorded_at=row.recorded_at,
                reason=row.reason,
            )
            for row in withheld_as_of(session, at)
        ],
    )
