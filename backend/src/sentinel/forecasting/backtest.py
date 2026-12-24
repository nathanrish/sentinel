"""Rolling-origin backtest: forecast each past week from what was known before it."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import NormalDist, fmean

from sentinel.forecasting.baseline import WEEKS_IN_BETWEEN, Model
from sentinel.forecasting.domain import CountDistribution

INTERVAL_LEVEL = 0.8
# Two years to learn from before the first test.
FIRST_TESTED_WEEK = 104
# Scores of nearby weeks are related, so the standard error looks this many weeks back.
_RELATED_WEEKS = 4


@dataclass(frozen=True, slots=True)
class Score:
    # Negative log probability of what happened. Lower is better.
    log_score: float
    absolute_error: float
    within_interval: bool


@dataclass(frozen=True, slots=True)
class Summary:
    weeks: int
    log_score: float
    mean_absolute_error: float
    coverage: float


@dataclass(frozen=True, slots=True)
class Comparison:
    """Mean difference in log score with its 95% interval. Below zero, the first model is better."""

    difference: float
    lower: float
    upper: float


def score(forecast: CountDistribution, count: int) -> Score:
    lower, upper = forecast.interval(INTERVAL_LEVEL)
    return Score(
        log_score=-forecast.log_probability(count),
        absolute_error=abs(count - forecast.mean),
        within_interval=lower <= count <= upper,
    )


def rolling_forecasts(
    counts: Sequence[int], model: Model, first_tested: int = FIRST_TESTED_WEEK
) -> list[CountDistribution]:
    return [model(counts[: week - WEEKS_IN_BETWEEN]) for week in range(first_tested, len(counts))]


def backtest(counts: Sequence[int], model: Model, first_tested: int = FIRST_TESTED_WEEK) -> list[Score]:
    forecasts = rolling_forecasts(counts, model, first_tested)
    return [score(forecast, count) for forecast, count in zip(forecasts, counts[first_tested:], strict=True)]


def summarise(scores: Sequence[Score]) -> Summary:
    return Summary(
        weeks=len(scores),
        log_score=fmean(item.log_score for item in scores),
        mean_absolute_error=fmean(item.absolute_error for item in scores),
        coverage=fmean(item.within_interval for item in scores),
    )


def compare(first: Sequence[Score], second: Sequence[Score]) -> Comparison:
    """Diebold-Mariano comparison with a Newey-West standard error."""
    differences = [a.log_score - b.log_score for a, b in zip(first, second, strict=True)]
    mean = fmean(differences)
    centred = [value - mean for value in differences]
    size = len(centred)

    def autocovariance(lag: int) -> float:
        return sum(a * b for a, b in zip(centred[lag:], centred, strict=False)) / size

    variance = autocovariance(0) + 2 * sum(
        (1 - lag / (_RELATED_WEEKS + 1)) * autocovariance(lag) for lag in range(1, _RELATED_WEEKS + 1)
    )
    margin = NormalDist().inv_cdf(0.975) * math.sqrt(max(0.0, variance) / size)
    return Comparison(mean, mean - margin, mean + margin)
