"""Hawkes models of daily counts: each KEV addition makes more additions likely for a while.

The form of the models and their test were declared in docs/research/kev-hawkes-protocol.md.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import minimize
from scipy.special import gammaln

from sentinel.forecasting.domain import CountDistribution

DAYS_PER_WEEK = 7
PATHS = 20_000
_SEED = 20261227
_MOST_TRIGGERED = 0.99
_SLOWEST_DECAY = 1 / 60
_SMALLEST = 1e-6
# Above this size a negative binomial cannot be told from a Poisson.
_LARGEST_SIZE = 1e4
# Triggered share and decay. The likelihood can have more than one peak.
_STARTS = ((0.1, 0.5), (0.5, 0.1), (0.8, 0.03))

type Counts = NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class Hawkes:
    # The steady rate a day.
    base: float
    # How many additions one addition causes.
    triggered: float
    # The share of the remaining influence that is lost each day.
    decay: float
    # Of the negative binomial of a day. None stands for a Poisson.
    size: float | None
    # The share of each weekday, from Monday.
    weekdays: tuple[float, ...]


def fit(counts: Sequence[int], *, overdispersed: bool = True) -> Hawkes:
    """Maximise the likelihood of daily counts that start on a Monday."""
    observed = np.asarray(counts, dtype=np.float64)
    weekdays = _weekday_shares(observed)
    factors = _factors(weekdays, len(observed))

    def loss(parameters: Counts) -> float:
        base, triggered, decay = parameters[:3]
        means = factors * (base + triggered * _influence(observed, decay)[:-1])
        size = math.exp(parameters[3]) if overdispersed else None
        return -float(np.sum(_log_probability(observed, means, size)))

    mean = max(_SMALLEST, float(observed.mean()))
    bounds = [(_SMALLEST, None), (0, _MOST_TRIGGERED), (_SLOWEST_DECAY, 1)]
    bounds += [(math.log(_SMALLEST), math.log(_LARGEST_SIZE))] if overdispersed else []
    fits = [
        minimize(
            loss,
            [mean * (1 - triggered), triggered, decay, *([0.0] if overdispersed else [])],
            method="L-BFGS-B",
            bounds=bounds,
        )
        for triggered, decay in _STARTS
    ]
    best = min(fits, key=lambda result: float(result.fun)).x
    return Hawkes(
        base=float(best[0]),
        triggered=float(best[1]),
        decay=float(best[2]),
        size=math.exp(best[3]) if overdispersed else None,
        weekdays=weekdays,
    )


def simulate(
    model: Hawkes, history: Sequence[int], days: int, paths: int, generator: np.random.Generator
) -> NDArray[np.int64]:
    """Continue a history that ends on a Sunday. Returns the count of each path on each day."""
    influence = np.full(paths, _influence(np.asarray(history, dtype=np.float64), model.decay)[-1])
    result = np.empty((paths, days), dtype=np.int64)
    for day, factor in enumerate(_factors(model.weekdays, days)):
        rate = factor * (model.base + model.triggered * influence)
        if model.size is not None:
            # A Poisson whose rate follows a gamma distribution is a negative binomial.
            rate = generator.gamma(model.size, rate / model.size)
        result[:, day] = generator.poisson(rate)
        influence = (1 - model.decay) * influence + model.decay * result[:, day]
    return result


def forecast_week(counts: Sequence[int], *, overdispersed: bool = True) -> CountDistribution:
    """The week after next, from daily counts of whole weeks. The week in between is not known yet."""
    model = fit(counts, overdispersed=overdispersed)
    paths = simulate(model, counts, 2 * DAYS_PER_WEEK, PATHS, np.random.default_rng(_SEED))
    totals = paths[:, DAYS_PER_WEEK:].sum(axis=1)
    mean = max(_SMALLEST, float(totals.mean()))
    return CountDistribution(mean, max(mean, float(totals.var())))


def _influence(counts: Counts, decay: float) -> Counts:
    """What earlier days add to each day, and as the last value to the day after them."""
    influence = np.zeros(len(counts) + 1)
    for day, count in enumerate(counts):
        influence[day + 1] = (1 - decay) * influence[day] + decay * count
    return influence


def _weekday_shares(counts: Counts) -> tuple[float, ...]:
    # One addition for each weekday keeps a quiet one from being impossible.
    totals = [1 + float(counts[day::DAYS_PER_WEEK].sum()) for day in range(DAYS_PER_WEEK)]
    return tuple(total / sum(totals) for total in totals)


def _factors(weekdays: Sequence[float], days: int) -> Counts:
    factors: Counts = DAYS_PER_WEEK * np.resize(np.asarray(weekdays), days)
    return factors


def _log_probability(counts: Counts, means: Counts, size: float | None) -> Counts:
    result: Counts
    if size is None:
        result = counts * np.log(means) - means - gammaln(counts + 1)
    else:
        result = (
            gammaln(counts + size)
            - gammaln(size)
            - gammaln(counts + 1)
            + size * np.log(size / (size + means))
            + counts * np.log(means / (size + means))
        )
    return result
