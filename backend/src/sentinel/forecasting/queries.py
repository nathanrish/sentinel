"""Read access to the prediction ledger."""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import Integer, Select, cast, func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from sentinel.forecasting.calibration import Calibration, ScoredWeek, check
from sentinel.forecasting.domain import CountDistribution
from sentinel.forecasting.models import Forecast, ForecastOutcome, WithheldForecast


@dataclass(frozen=True, slots=True)
class TrackRecord:
    """Averages over scored forecasts. They are None until one is scored."""

    scored: int
    log_score: float | None
    mean_absolute_error: float | None
    coverage: float | None


def list_forecasts(session: Session, model_version: str, limit: int) -> list[Forecast]:
    newest = select(Forecast).where(Forecast.model_version == model_version)
    return list(session.scalars(with_details(newest).order_by(Forecast.week_start.desc()).limit(limit)))


def with_details(forecasts: Select[Forecast]) -> Select[Forecast]:
    """Read the outcome and the corrections along with each forecast."""
    return forecasts.options(
        joinedload(Forecast.outcome).joinedload(ForecastOutcome.run), selectinload(Forecast.corrections)
    )


def latest_withheld(session: Session, model_version: str, week: date) -> WithheldForecast | None:
    return session.scalar(
        select(WithheldForecast)
        .where(WithheldForecast.model_version == model_version, WithheldForecast.week_start == week)
        .order_by(WithheldForecast.recorded_at.desc())
        .limit(1)
    )


def track_record(session: Session, model_version: str) -> TrackRecord:
    row = session.execute(
        select(
            func.count(),
            func.avg(ForecastOutcome.log_score),
            func.avg(ForecastOutcome.absolute_error),
            func.avg(cast(ForecastOutcome.within_interval, Integer)),
        )
        .join(Forecast, Forecast.id == ForecastOutcome.forecast_id)
        .where(Forecast.model_version == model_version)
    ).one()
    scored, log_score, error, coverage = row
    return TrackRecord(scored, log_score, error, None if coverage is None else float(coverage))


def calibration(session: Session, model_version: str) -> Calibration:
    rows = session.execute(
        select(Forecast, ForecastOutcome)
        .join(ForecastOutcome, ForecastOutcome.forecast_id == Forecast.id)
        .where(Forecast.model_version == model_version)
        .order_by(Forecast.week_start)
    )
    return check(
        [
            ScoredWeek(
                CountDistribution(forecast.mean, forecast.variance), outcome.count, outcome.within_interval
            )
            for forecast, outcome in rows
        ]
    )
