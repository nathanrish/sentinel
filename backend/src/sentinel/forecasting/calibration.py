"""Checks whether the forecasts still say as much as they claim."""

import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from statistics import fmean

from sentinel.forecasting.domain import CountDistribution

# Half a year. Even then, a model that keeps its 80% falls below the limit by chance in about 1 of 8 cases.
CHECKED_WEEKS = 26
# The interval claims 80%.
LOWEST_COVERAGE = 0.7
BINS = 5


class CalibrationStatus(StrEnum):
    TOO_FEW_WEEKS = "too few weeks"
    GOOD = "good"
    DEGRADED = "degraded"


@dataclass(frozen=True, slots=True)
class ScoredWeek:
    forecast: CountDistribution
    count: int
    within_interval: bool


@dataclass(frozen=True, slots=True)
class CalibrationBin:
    """The weeks whose count fell into this part of the forecast distribution."""

    lower: float
    upper: float
    weeks: int


@dataclass(frozen=True, slots=True)
class Calibration:
    status: CalibrationStatus
    weeks: int
    coverage: float | None
    bins: tuple[CalibrationBin, ...]


def check(scored: Sequence[ScoredWeek]) -> Calibration:
    """Judge the newest weeks by their coverage. The weeks come oldest first."""
    newest = scored[-CHECKED_WEEKS:]
    coverage = fmean(week.within_interval for week in newest) if newest else None
    status = CalibrationStatus.GOOD
    if coverage is None or len(newest) < CHECKED_WEEKS:
        status = CalibrationStatus.TOO_FEW_WEEKS
    elif coverage < LOWEST_COVERAGE:
        status = CalibrationStatus.DEGRADED
    return Calibration(status, len(newest), coverage, sort_into_bins(scored))


def sort_into_bins(scored: Sequence[ScoredWeek]) -> tuple[CalibrationBin, ...]:
    weeks = Counter(min(int(position(week.forecast, week.count) * BINS), BINS - 1) for week in scored)
    return tuple(CalibrationBin(number / BINS, (number + 1) / BINS, weeks[number]) for number in range(BINS))


def position(forecast: CountDistribution, count: int) -> float:
    """The share of the distribution below this count, with half of the count's own probability."""
    below = math.fsum(math.exp(forecast.log_probability(lower)) for lower in range(count))
    return below + math.exp(forecast.log_probability(count)) / 2
