import numpy as np
import pytest

from sentinel.forecasting.domain import CountDistribution
from sentinel.research.hawkes import Hawkes, fit, forecast_week, simulate

WORKING_DAYS = (0.19, 0.19, 0.19, 0.19, 0.18, 0.03, 0.03)
WEEKS = 600


@pytest.mark.case("P4-01.1")
@pytest.mark.parametrize("size", [None, 2.0])
def test_known_parameters_are_recovered(size: float | None) -> None:
    truth = Hawkes(base=1.0, triggered=0.5, decay=0.3, size=size, weekdays=WORKING_DAYS)
    counts = simulate(truth, [], 7 * WEEKS, 1, np.random.default_rng(1))[0].tolist()

    fitted = fit(counts, overdispersed=size is not None)

    assert fitted.base == pytest.approx(truth.base, rel=0.2)
    assert fitted.triggered == pytest.approx(truth.triggered, abs=0.1)
    assert fitted.decay == pytest.approx(truth.decay, abs=0.1)
    # Observed shares differ a little from the model's, since earlier days add to a day too.
    assert fitted.weekdays == pytest.approx(truth.weekdays, abs=0.03)
    if size is not None:
        assert fitted.size == pytest.approx(size, rel=0.2)


@pytest.mark.case("P4-01.1")
def test_independent_days_show_no_triggering() -> None:
    counts = np.random.default_rng(2).poisson(1.5, 7 * WEEKS).tolist()
    assert fit(counts).triggered < 0.1


def test_forecast_of_independent_days_is_their_average() -> None:
    counts = np.random.default_rng(3).poisson(1.0, 7 * WEEKS).tolist()
    forecast = forecast_week(counts)
    assert forecast.mean == pytest.approx(7, rel=0.1)
    assert forecast.variance == pytest.approx(7, rel=0.2)


def test_recent_additions_raise_the_forecast_and_it_repeats() -> None:
    truth = Hawkes(base=0.5, triggered=0.7, decay=0.1, size=None, weekdays=(1 / 7,) * 7)
    counts = simulate(truth, [], 7 * 200, 1, np.random.default_rng(4))[0].tolist()
    quiet, busy = [*counts, *[0] * 14], [*counts, *[6] * 14]
    assert forecast_week(busy).mean > forecast_week(quiet).mean + 5
    assert forecast_week(busy) == forecast_week(busy)
    assert isinstance(forecast_week(quiet), CountDistribution)
