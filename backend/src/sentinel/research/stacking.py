"""Combines forecasts of the weekly KEV count, with weights learned from past forecasts (O1-01)."""

import math
from collections import Counter
from collections.abc import Collection, Sequence
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from functools import partial
from statistics import fmean
from typing import Any

import numpy as np

from sentinel.forecasting.backtest import (
    FIRST_TESTED_WEEK,
    INTERVAL_LEVEL,
    Score,
    compare,
    rolling_forecasts,
    score,
    summarise,
)
from sentinel.forecasting.baseline import WEEKS_IN_BETWEEN, negative_binomial
from sentinel.forecasting.dataset import count_weeks
from sentinel.forecasting.domain import CountDistribution
from sentinel.research.hawkes import DAYS_PER_WEEK, forecast_week

BASELINE = "13 weeks"
CANDIDATE = "stacking"
VARIANT = "equal weights"
# The weights of the first tested week learn from the weeks between.
FIRST_MEMBER_WEEK = 78
_STEPS = 500

type Members = dict[str, list[CountDistribution]]


@dataclass(frozen=True, slots=True)
class Pool:
    """The weighted mean of several distributions."""

    members: tuple[CountDistribution, ...]
    weights: tuple[float, ...]

    @property
    def mean(self) -> float:
        return math.fsum(
            weight * member.mean for weight, member in zip(self.weights, self.members, strict=True)
        )

    def probability(self, count: int) -> float:
        return math.fsum(
            weight * math.exp(member.log_probability(count))
            for weight, member in zip(self.weights, self.members, strict=True)
        )

    def quantile(self, share: float) -> int:
        count, cumulative = 0, self.probability(0)
        while cumulative < share:
            count += 1
            cumulative += self.probability(count)
        return count

    def score(self, count: int) -> Score:
        tail = (1 - INTERVAL_LEVEL) / 2
        return Score(
            log_score=-math.log(self.probability(count)),
            absolute_error=abs(count - self.mean),
            within_interval=self.quantile(tail) <= count <= self.quantile(1 - tail),
        )


def stacking_weights(log_probabilities: Sequence[Sequence[float]]) -> tuple[float, ...]:
    """The weights with the best log score on these weeks. A row is a week, a column a member."""
    given = np.asarray(log_probabilities, dtype=float)
    # Only ratios within a week matter, so the largest becomes 1.
    likelihood = np.exp(given - given.max(axis=1, keepdims=True))
    weights = np.full(given.shape[1], 1 / given.shape[1])
    for _ in range(_STEPS):
        share = likelihood * weights
        weights = (share / share.sum(axis=1, keepdims=True)).mean(axis=0)
    return tuple(float(weight) for weight in weights)


def stack(members: Members, counts: Sequence[int], first_member_week: int, first_tested: int) -> list[Pool]:
    """A pool for each tested week. Its weights know only weeks whose count was known by then."""
    forecasts = list(zip(*members.values(), strict=True))
    said = [
        [forecast.log_probability(count) for forecast in week]
        for week, count in zip(forecasts, counts[first_member_week:], strict=True)
    ]
    return [
        Pool(
            forecasts[week - first_member_week],
            stacking_weights(said[: week - WEEKS_IN_BETWEEN - first_member_week]),
        )
        for week in range(first_tested, len(counts))
    ]


def member_forecasts(daily: Sequence[int], weekly: Sequence[int]) -> Members:
    """What each member said for each week from what was known before it."""
    members = {
        BASELINE: rolling_forecasts(weekly, negative_binomial, FIRST_MEMBER_WEEK),
        **{
            f"{window} weeks": rolling_forecasts(
                weekly, partial(negative_binomial, window=window), FIRST_MEMBER_WEEK
            )
            for window in (4, 52)
        },
    }
    members["hawkes"] = [
        forecast_week(daily[: (week - WEEKS_IN_BETWEEN) * DAYS_PER_WEEK])
        for week in range(FIRST_MEMBER_WEEK, len(weekly))
    ]
    return members


def run_stacking_trial(listed_on: Collection[date], known_on: date) -> dict[str, Any]:
    """Every figure of the declared test. The candidate wins if its whole interval lies below zero."""
    weeks = count_weeks(listed_on, known_on)
    by_day = Counter(listed_on)
    daily = [
        by_day[weeks.first_week + timedelta(days=day)] for day in range(len(weeks.counts) * DAYS_PER_WEEK)
    ]
    members = member_forecasts(daily, weeks.counts)
    tested = weeks.counts[FIRST_TESTED_WEEK:]
    scores = {
        name: [score(item, count) for item, count in zip(said[-len(tested) :], tested, strict=True)]
        for name, said in members.items()
    }
    pools = stack(members, weeks.counts, FIRST_MEMBER_WEEK, FIRST_TESTED_WEEK)
    equal = (1 / len(members),) * len(members)
    scores[CANDIDATE] = [pool.score(count) for pool, count in zip(pools, tested, strict=True)]
    scores[VARIANT] = [
        Pool(pool.members, equal).score(count) for pool, count in zip(pools, tested, strict=True)
    ]
    return {
        "dataset": weeks.sha256,
        "models": {name: asdict(summarise(found)) for name, found in scores.items()},
        "against the baseline": {
            name: asdict(compare(found, scores[BASELINE]))
            for name, found in scores.items()
            if name != BASELINE
        },
        "mean weights": {
            name: fmean(pool.weights[number] for pool in pools) for number, name in enumerate(members)
        },
        "last weights": dict(zip(members, pools[-1].weights, strict=True)),
    }
