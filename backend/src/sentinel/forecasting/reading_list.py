"""Which new CVEs an analyst should read first, from the stored forecasts (ADR-045)."""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from sentinel.forecasting.models import ListingForecastDay, ListingScore, WithheldListingForecast

# Of the CVEs published on one day.
SHARE = 0.05


@dataclass(frozen=True, slots=True)
class PastRecord:
    """How many of the CVEs that CISA listed within 30 days were on the lists."""

    first_day: date
    last_day: date
    listed: int
    found: int
    # The same number of CVEs each day, but those with the highest EPSS scores.
    found_by_epss: int


# From forecasts of past months (docs/research/kev-reading-list-result.md), by model version.
TESTED: Mapping[str, PastRecord] = {
    "kev-30d-logistic/1": PastRecord(date(2025, 7, 1), date(2026, 11, 24), 134, 62, 41),
}


@dataclass(frozen=True, slots=True)
class ReadingDay:
    published_on: date
    model_version: str
    issued_at: datetime
    # New CVEs of the day that were not in KEV yet.
    published: int
    # The most important first.
    cve_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class MissingDay:
    published_on: date
    reason: str


def first_to_read(scores: Mapping[str, float]) -> tuple[str, ...]:
    """The share of a day's CVEs with the highest scores, rounded up. Equal scores go by ID."""
    ranked = sorted(scores, key=lambda cve_id: (-scores[cve_id], cve_id))
    return tuple(ranked[: math.ceil(SHARE * len(ranked))])


def reading_days(session: Session, number: int) -> list[ReadingDay]:
    """The lists of the newest days, newest first."""
    newest = select(ListingForecastDay).order_by(ListingForecastDay.published_on.desc()).limit(number)
    return [
        ReadingDay(
            published_on=day.published_on,
            model_version=day.model_version,
            issued_at=day.issued_at,
            published=len(day.forecasts),
            cve_ids=_by_model(day),
        )
        for day in session.scalars(newest)
    ]


def missing_days(session: Session, since: date) -> list[MissingDay]:
    """The days from this one on that have no list, and why. Newest first."""
    withheld = (
        select(WithheldListingForecast)
        .where(WithheldListingForecast.published_on >= since)
        .order_by(WithheldListingForecast.published_on.desc())
    )
    return [MissingDay(row.published_on, row.reason) for row in session.scalars(withheld)]


def live_record(session: Session, model_version: str) -> PastRecord | None:
    """The same count for the forecasts that SENTINEL itself issued. None until one has an outcome."""
    rows: Sequence[tuple[ListingForecastDay, list[str]]] = [
        (day, listed)
        for day, listed in session.execute(
            select(ListingForecastDay, ListingScore.listed)
            .join(
                ListingScore,
                (ListingScore.published_on == ListingForecastDay.published_on)
                & (ListingScore.model_version == ListingForecastDay.model_version),
            )
            .where(ListingForecastDay.model_version == model_version)
            .order_by(ListingForecastDay.published_on)
        )
    ]
    if not rows:
        return None
    return PastRecord(
        first_day=rows[0][0].published_on,
        last_day=rows[-1][0].published_on,
        listed=sum(len(listed) for _, listed in rows),
        found=sum(len(set(listed) & set(_by_model(day))) for day, listed in rows),
        found_by_epss=sum(len(set(listed) & set(_by_epss(day))) for day, listed in rows),
    )


def _by_model(day: ListingForecastDay) -> tuple[str, ...]:
    return first_to_read({cve_id: pair[0] for cve_id, pair in day.forecasts.items()})


def _by_epss(day: ListingForecastDay) -> tuple[str, ...]:
    # The benchmark rises with the EPSS score, so it gives the same order.
    return first_to_read({cve_id: pair[1] for cve_id, pair in day.forecasts.items()})
