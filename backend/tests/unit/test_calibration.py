import numpy as np
import pytest

from sentinel.forecasting.calibration import ScoredWeek, position, sort_into_bins
from sentinel.forecasting.domain import CountDistribution

WEEKS = 2000


def scored(claimed: CountDistribution, true: CountDistribution) -> list[ScoredWeek]:
    size = true.mean**2 / (true.variance - true.mean)
    counts = np.random.default_rng(1).negative_binomial(size, size / (size + true.mean), WEEKS)
    return [ScoredWeek(claimed, int(count), True) for count in counts]


@pytest.mark.case("P5-01.4")
def test_right_forecasts_fill_the_bins_evenly() -> None:
    forecast = CountDistribution(30, 90)
    bins = sort_into_bins(scored(forecast, forecast))
    assert [item.lower for item in bins] == [0, 0.2, 0.4, 0.6, 0.8]
    assert [item.upper for item in bins] == [0.2, 0.4, 0.6, 0.8, 1]
    assert sum(item.weeks for item in bins) == WEEKS
    assert all(item.weeks == pytest.approx(WEEKS / 5, rel=0.25) for item in bins)


@pytest.mark.case("P5-01.4")
def test_too_low_forecasts_fill_the_upper_side() -> None:
    bins = sort_into_bins(scored(CountDistribution(20, 60), CountDistribution(30, 90)))
    assert bins[-1].weeks > WEEKS / 2 > 10 * bins[0].weeks


def test_position_splits_the_probability_of_the_count() -> None:
    certain_zero = CountDistribution(1e-9, 1e-9)
    assert position(certain_zero, 0) == pytest.approx(0.5)
    assert position(certain_zero, 5) == pytest.approx(1)
