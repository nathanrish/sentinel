"""The baseline model: the recent average, with a spread learned from the average's past errors."""

from collections.abc import Callable, Sequence
from statistics import fmean

from sentinel.forecasting.domain import CountDistribution, InsufficientHistoryError

# Change the version whenever a change to the model can alter a forecast.
MODEL_VERSION = "kev-weekly-negbin13/1"

# A forecast must exist before its week starts, when the week in between is still incomplete.
WEEKS_IN_BETWEEN = 1
WINDOW = 13
MINIMUM_WEEKS = 52
# Keeps a run of empty weeks from claiming that an addition is impossible.
_MINIMUM_MEAN = 0.5

type Model = Callable[[Sequence[int]], CountDistribution]


def _recent_mean(history: Sequence[int], window: int = WINDOW) -> float:
    return max(_MINIMUM_MEAN, fmean(history[-window:]))


def _require_enough(history: Sequence[int]) -> None:
    if len(history) < MINIMUM_WEEKS:
        raise InsufficientHistoryError(
            f"The model needs {MINIMUM_WEEKS} complete weeks and has {len(history)}."
        )


def poisson(history: Sequence[int]) -> CountDistribution:
    """The reference that the baseline has to beat."""
    _require_enough(history)
    mean = _recent_mean(history)
    return CountDistribution(mean, mean)


def negative_binomial(history: Sequence[int], window: int = WINDOW) -> CountDistribution:
    _require_enough(history)
    mean = _recent_mean(history, window)
    # Compare each past week with what the average would have said at the time.
    ratios = []
    for week in range(window + WEEKS_IN_BETWEEN, len(history)):
        expected = _recent_mean(history[: week - WEEKS_IN_BETWEEN], window)
        ratios.append((history[week] - expected) ** 2 / expected)
    return CountDistribution(mean, mean * max(1.0, fmean(ratios)))
