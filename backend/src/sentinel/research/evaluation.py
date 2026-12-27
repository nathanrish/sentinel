"""Scores of probabilities for a rare event, with bootstrap intervals over weeks of publication."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date

import numpy as np
from numpy.typing import NDArray

from sentinel.forecasting.domain import week_start

Vector = NDArray[np.float64]
# The declared interval of a comparison. Two candidates at this level give 95% together.
COMPARISON_LEVEL = 0.975
LEVEL = 0.95
COMPARISON_SAMPLES = 10_000
# The other metrics need a new ranking in each sample, and decide nothing.
METRIC_SAMPLES = 1_000
TOP_SHARES = (0.001, 0.01, 0.05)


@dataclass(frozen=True, slots=True)
class Estimate:
    value: float
    lower: float
    upper: float


@dataclass(frozen=True, slots=True)
class Bin:
    count: int
    predicted: float
    observed: float


class Weeks:
    """Resamples whole weeks, because CVEs published together share causes."""

    def __init__(self, published_on: Sequence[date], seed: int) -> None:
        ordinals = np.array([week_start(day).toordinal() for day in published_on])
        self._weeks, self._week_of = np.unique(ordinals, return_inverse=True)
        self._seed = seed

    def difference(self, first: Vector, second: Vector) -> Estimate:
        """The mean difference of two losses per CVE. Below zero, the first is better."""
        differences = first - second
        sums = np.bincount(self._week_of, differences, len(self._weeks))
        sizes = np.bincount(self._week_of, minlength=len(self._weeks))
        counts = self._samples(COMPARISON_SAMPLES)
        return _estimate(float(differences.mean()), counts @ sums / (counts @ sizes), COMPARISON_LEVEL)

    def estimate(self, metric: Callable[[Vector], float]) -> Estimate:
        """A metric that takes the weight of each CVE."""
        whole = metric(np.ones(len(self._week_of)))
        samples = [metric(counts[self._week_of]) for counts in self._samples(METRIC_SAMPLES)]
        return _estimate(whole, np.array(samples), LEVEL)

    def _samples(self, number: int) -> Vector:
        """How often each sample holds each week."""
        size = len(self._weeks)
        generator = np.random.default_rng(self._seed)
        return generator.multinomial(size, np.full(size, 1 / size), size=number).astype(np.float64)


def _estimate(value: float, samples: Vector, level: float) -> Estimate:
    # A sample without any positive has no ranking metric.
    lower, upper = np.nanquantile(samples, [(1 - level) / 2, (1 + level) / 2])
    return Estimate(value, float(lower), float(upper))


def log_losses(outcomes: NDArray[np.int64], probabilities: Vector) -> Vector:
    losses: Vector = -np.log(np.where(outcomes == 1, probabilities, 1 - probabilities))
    return losses


def squared_errors(outcomes: NDArray[np.int64], probabilities: Vector) -> Vector:
    errors: Vector = (probabilities - outcomes) ** 2
    return errors


def weighted_mean(losses: Vector) -> Callable[[Vector], float]:
    return lambda weights: float(np.average(losses, weights=weights))


class Ranking:
    """How well scores put the positives first. CVEs with the same score share their place."""

    def __init__(self, outcomes: NDArray[np.int64], scores: Vector) -> None:
        self._order = np.argsort(-scores, kind="stable")
        ordered = scores[self._order]
        self._ends = np.flatnonzero(np.append(np.diff(ordered) != 0, True))
        self._positive = outcomes[self._order].astype(np.float64)

    def average_precision(self, weights: Vector) -> float:
        found, seen = self._found_and_seen(weights)
        if found[-1] == 0:
            return float("nan")
        with np.errstate(invalid="ignore", divide="ignore"):
            precision = np.where(seen > 0, found / seen, 0.0)
        return float(np.sum(np.diff(found, prepend=0.0) * precision) / found[-1])

    def recall_at(self, share: float) -> Callable[[Vector], float]:
        def recall(weights: Vector) -> float:
            found, seen = self._found_and_seen(weights)
            return self._found_in_top(found, seen, share) / found[-1] if found[-1] else float("nan")

        return recall

    def precision_at(self, share: float) -> Callable[[Vector], float]:
        def precision(weights: Vector) -> float:
            found, seen = self._found_and_seen(weights)
            return self._found_in_top(found, seen, share) / (share * float(seen[-1]))

        return precision

    def _found_and_seen(self, weights: Vector) -> tuple[Vector, Vector]:
        """Positives and CVEs down to the end of each group of equal scores."""
        ordered = weights[self._order]
        return np.cumsum(ordered * self._positive)[self._ends], np.cumsum(ordered)[self._ends]

    @staticmethod
    def _found_in_top(found: Vector, seen: Vector, share: float) -> float:
        """Within a group of equal scores, positives count as spread evenly."""
        return float(np.interp(share * seen[-1], np.append(0.0, seen), np.append(0.0, found)))


def reliability(outcomes: NDArray[np.int64], probabilities: Vector, edges: Sequence[float]) -> list[Bin]:
    """Predicted against observed share, in groups with these limits of the predicted probability."""
    group = np.digitize(probabilities, edges)
    return [
        Bin(int(chosen.sum()), float(probabilities[chosen].mean()), float(outcomes[chosen].mean()))
        for number in range(len(edges) + 1)
        if (chosen := group == number).any()
    ]
