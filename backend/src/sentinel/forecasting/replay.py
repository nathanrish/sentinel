"""The prediction ledger as it was at an earlier moment, and forecasts made again (ADR-044)."""

import math
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from sentinel.forecasting.baseline import MODEL_VERSION, negative_binomial
from sentinel.forecasting.dataset import count_weeks
from sentinel.forecasting.domain import WEEK
from sentinel.forecasting.models import Forecast, WithheldForecast
from sentinel.forecasting.queries import with_details


@dataclass(frozen=True, slots=True)
class Reproduction:
    # Whether the evidence gives the very counts that the forecast was made from.
    same_data: bool
    # Whether the model gives the same forecast again. None if the model has changed since.
    same_forecast: bool | None


def forecasts_as_of(session: Session, moment: datetime) -> list[Forecast]:
    """Every forecast issued by then. The caller hides what became known about them later."""
    issued = select(Forecast).where(Forecast.issued_at <= moment).order_by(Forecast.week_start.desc())
    return list(session.scalars(with_details(issued)))


def withheld_as_of(session: Session, moment: datetime) -> list[WithheldForecast]:
    recorded = select(WithheldForecast).where(WithheldForecast.recorded_at <= moment)
    return list(session.scalars(recorded.order_by(WithheldForecast.recorded_at.desc())))


def reproduce(forecast: Forecast, listed_on: Collection[date]) -> Reproduction:
    """Make the forecast again from the listing dates in its evidence."""
    dataset = count_weeks(listed_on, known_on=forecast.week_start - WEEK)
    if forecast.model_version != MODEL_VERSION:
        return Reproduction(dataset.sha256 == forecast.dataset_sha256, None)
    again = negative_binomial(dataset.counts)
    return Reproduction(
        same_data=dataset.sha256 == forecast.dataset_sha256,
        same_forecast=math.isclose(again.mean, forecast.mean)
        and math.isclose(again.variance, forecast.variance),
    )
