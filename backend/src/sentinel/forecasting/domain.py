"""Weeks, count distributions and the reasons a forecast is withheld."""

import math
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import ClassVar

WEEK = timedelta(days=7)

# Below this share of Poisson variance the extra term is numerical noise.
_POISSON_TOLERANCE = 1.001


class ForecastWithheldError(Exception):
    """A forecast was not issued for a known reason. The message is safe to show to users."""

    code: ClassVar[str] = "withheld"


class StaleSourceError(ForecastWithheldError):
    code = "stale_source"


class InsufficientHistoryError(ForecastWithheldError):
    code = "insufficient_history"


def week_start(day: date) -> date:
    """The Monday of the week that holds this day."""
    return day - timedelta(days=day.weekday())


def start_of(day: date) -> datetime:
    return datetime.combine(day, time(), UTC)


@dataclass(frozen=True, slots=True)
class CountDistribution:
    """A negative binomial given by its mean and variance, or a Poisson if they are equal."""

    mean: float
    variance: float

    def __post_init__(self) -> None:
        if not (0 < self.mean <= self.variance < math.inf):
            raise ValueError("needs a positive mean and a finite variance that is not below it")

    @property
    def is_poisson(self) -> bool:
        return self.variance <= self.mean * _POISSON_TOLERANCE

    def log_probability(self, count: int) -> float:
        if self.is_poisson:
            return count * math.log(self.mean) - self.mean - math.lgamma(count + 1)
        size = self.mean**2 / (self.variance - self.mean)
        return (
            math.lgamma(count + size)
            - math.lgamma(size)
            - math.lgamma(count + 1)
            + size * math.log(size / (size + self.mean))
            + count * math.log(self.mean / (size + self.mean))
        )

    def quantile(self, share: float) -> int:
        """The smallest count that at least this share of the probability does not exceed."""
        if not 0 < share < 1:
            raise ValueError("the share must lie between 0 and 1")
        count, cumulative = 0, math.exp(self.log_probability(0))
        while cumulative < share:
            count += 1
            cumulative += math.exp(self.log_probability(count))
        return count

    def probabilities(self, share: float) -> list[float]:
        """The probability of each count from zero, up to the quantile of this share."""
        return [math.exp(self.log_probability(count)) for count in range(self.quantile(share) + 1)]

    def interval(self, level: float) -> tuple[int, int]:
        """The central interval that holds at least this share of the probability."""
        tail = (1 - level) / 2
        return self.quantile(tail), self.quantile(1 - tail)
