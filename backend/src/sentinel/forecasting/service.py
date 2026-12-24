"""Issues, scores and corrects forecasts."""

import logging
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from sentinel.forecasting.backtest import INTERVAL_LEVEL, score
from sentinel.forecasting.baseline import MODEL_VERSION, negative_binomial
from sentinel.forecasting.dataset import count_weeks
from sentinel.forecasting.domain import (
    WEEK,
    CountDistribution,
    ForecastWithheldError,
    StaleSourceError,
    start_of,
    week_start,
)
from sentinel.forecasting.models import Forecast, ForecastCorrection, ForecastOutcome, WithheldForecast
from sentinel.intelligence.domain import KEV_SOURCE_ID
from sentinel.intelligence.queries import list_kev_dates_as_of
from sentinel.platform.db import SessionFactory
from sentinel.provenance.domain import Freshness, freshness
from sentinel.provenance.models import SourceRun
from sentinel.provenance.queries import first_complete_run_since, latest_complete_run

logger = logging.getLogger(__name__)


def _now() -> datetime:
    return datetime.now(UTC)


class ForecastService:
    def __init__(
        self, sessions: SessionFactory, stale_after: timedelta, clock: Callable[[], datetime] = _now
    ) -> None:
        self._sessions = sessions
        self._stale_after = stale_after
        self._clock = clock

    def update(self) -> None:
        """Score finished weeks, then issue the forecast for next week. Safe to repeat."""
        self.score_finished()
        self.issue(week_start(self._clock().date()) + WEEK)

    def issue(self, target: date) -> None:
        """Issue the forecast for a week that starts on this Monday, unless it exists."""
        now = self._clock()
        if now >= start_of(target):
            raise ValueError(f"The week of {target} has started, so it can no longer be forecast.")
        try:
            with self._sessions.begin() as session:
                if not self._exists(session, target):
                    self._issue(session, target, now)
        except ForecastWithheldError as error:
            self._record_withheld(target, now, error)

    @staticmethod
    def _exists(session: Session, target: date) -> bool:
        return (
            session.scalar(
                select(Forecast.id).where(
                    Forecast.week_start == target, Forecast.model_version == MODEL_VERSION
                )
            )
            is not None
        )

    def _issue(self, session: Session, target: date, now: datetime) -> None:
        run = self._current_run(session, now)
        cutoff = _retrieved_at(run)
        # The model expects data up to the week before the one in between.
        if run.started_at < start_of(target - WEEK):
            logger.info("forecast waits for a collection from this week", extra={"week": target})
            return
        dataset = count_weeks(list_kev_dates_as_of(session, cutoff), known_on=(target - WEEK))
        distribution = negative_binomial(dataset.counts)
        lower, upper = distribution.interval(INTERVAL_LEVEL)
        issued = session.scalar(
            insert(Forecast)
            .values(
                id=uuid4(),
                week_start=target,
                model_version=MODEL_VERSION,
                issued_at=now,
                data_cutoff=cutoff,
                run_id=run.id,
                dataset_sha256=dataset.sha256,
                mean=distribution.mean,
                variance=distribution.variance,
                interval_level=INTERVAL_LEVEL,
                lower=lower,
                upper=upper,
            )
            .on_conflict_do_nothing()
            .returning(Forecast.id)
        )
        if issued:
            logger.info("forecast issued", extra={"week": target, "forecast_id": issued})

    def _current_run(self, session: Session, now: datetime) -> SourceRun:
        run = latest_complete_run(session, KEV_SOURCE_ID)
        if run is None:
            raise StaleSourceError("KEV has never been collected completely.")
        if freshness(run.finished_at, self._stale_after, now) is Freshness.STALE:
            raise StaleSourceError(
                f"The last complete collection of KEV was on {run.finished_at:%d %B %Y at %H:%M} UTC."
            )
        return run

    def _record_withheld(self, target: date, now: datetime, error: ForecastWithheldError) -> None:
        logger.warning("forecast withheld", extra={"week": target, "code": error.code, "reason": str(error)})
        with self._sessions.begin() as session:
            session.execute(
                insert(WithheldForecast)
                .values(
                    week_start=target,
                    model_version=MODEL_VERSION,
                    recorded_at=now,
                    reason_code=error.code,
                    reason=str(error),
                )
                .on_conflict_do_nothing()
            )

    def score_finished(self) -> None:
        """Score each forecast whose week has ended, from the first complete collection after it."""
        now = self._clock()
        with self._sessions.begin() as session:
            unscored = session.scalars(
                select(Forecast)
                .where(
                    ~select(ForecastOutcome).where(ForecastOutcome.forecast_id == Forecast.id).exists(),
                    Forecast.week_start <= now.date() - WEEK,
                )
                .order_by(Forecast.week_start)
            )
            for forecast in unscored:
                self._score(session, forecast, now)

    def _score(self, session: Session, forecast: Forecast, now: datetime) -> None:
        run = first_complete_run_since(session, KEV_SOURCE_ID, start_of(forecast.week_start + WEEK))
        if run is None:
            return
        listed = list_kev_dates_as_of(session, _retrieved_at(run))
        count = sum(week_start(day) == forecast.week_start for day in listed)
        result = score(CountDistribution(forecast.mean, forecast.variance), count)
        session.execute(
            insert(ForecastOutcome)
            .values(
                forecast_id=forecast.id,
                run_id=run.id,
                scored_at=now,
                count=count,
                log_score=result.log_score,
                absolute_error=result.absolute_error,
                within_interval=result.within_interval,
            )
            .on_conflict_do_nothing()
        )
        logger.info("forecast scored", extra={"week": forecast.week_start, "count": count})

    def correct(self, forecast_id: UUID, explanation: str) -> None:
        """Attach a correction to a forecast."""
        if not explanation.strip():
            raise ValueError("A correction needs an explanation.")
        with self._sessions.begin() as session:
            if session.get(Forecast, forecast_id) is None:
                raise LookupError(f"There is no forecast {forecast_id}.")
            session.add(
                ForecastCorrection(
                    forecast_id=forecast_id, recorded_at=self._clock(), explanation=explanation.strip()
                )
            )


def _retrieved_at(run: SourceRun) -> datetime:
    if run.retrieved_at is None:
        raise RuntimeError(f"Run {run.id} succeeded without a retrieval time.")
    return run.retrieved_at
