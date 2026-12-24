import math
from datetime import date

import pytest

from sentinel.forecasting.baseline import MINIMUM_WEEKS, WINDOW, negative_binomial
from sentinel.forecasting.dataset import FIRST_WEEK, count_weeks
from sentinel.forecasting.domain import CountDistribution, InsufficientHistoryError

OVERDISPERSED = [2, 9, 1, 14, 5, 3, 20, 4] * 10


@pytest.mark.case("S2-01.1")
def test_weeks_run_monday_to_sunday_and_empty_weeks_are_zero() -> None:
    sunday, monday = date(2023, 1, 8), date(2023, 1, 9)
    dates = [date(2022, 12, 31), FIRST_WEEK, sunday, monday, date(2023, 1, 25)]
    dataset = count_weeks(dates, known_on=date(2023, 1, 30))
    assert (dataset.first_week, dataset.counts) == (FIRST_WEEK, (2, 1, 0, 1))


@pytest.mark.case("S2-01.3")
@pytest.mark.parametrize(
    ("known_on", "counts"), [(date(2023, 1, 15), (1,)), (date(2023, 1, 16), (1, 1)), (FIRST_WEEK, ())]
)
def test_a_week_in_progress_is_left_out(known_on: date, counts: tuple[int, ...]) -> None:
    assert count_weeks([date(2023, 1, 3), date(2023, 1, 10)], known_on).counts == counts


@pytest.mark.case("S2-02.1")
def test_overdispersed_counts_give_a_proper_distribution() -> None:
    forecast = negative_binomial(OVERDISPERSED)
    assert forecast.variance > forecast.mean
    assert forecast.mean == pytest.approx(sum(OVERDISPERSED[-WINDOW:]) / WINDOW)
    probabilities = [math.exp(forecast.log_probability(count)) for count in range(1000)]
    assert sum(probabilities) == pytest.approx(1)
    assert sum(count * p for count, p in enumerate(probabilities)) == pytest.approx(forecast.mean)
    second_moment = sum(count**2 * p for count, p in enumerate(probabilities))
    assert second_moment - forecast.mean**2 == pytest.approx(forecast.variance)


@pytest.mark.case("S2-02.2")
def test_even_counts_give_a_poisson() -> None:
    forecast = negative_binomial([4, 5] * 40)
    assert forecast.is_poisson
    assert forecast.log_probability(0) == pytest.approx(-forecast.mean)


@pytest.mark.case("S2-02.3")
def test_all_zero_history_never_rules_out_an_addition() -> None:
    forecast = negative_binomial([0] * MINIMUM_WEEKS)
    assert math.isfinite(forecast.log_probability(30))


@pytest.mark.case("S2-02.3")
def test_short_history_is_refused() -> None:
    with pytest.raises(InsufficientHistoryError, match="needs 52 complete weeks and has 51"):
        negative_binomial([3] * (MINIMUM_WEEKS - 1))


@pytest.mark.parametrize(("mean", "variance"), [(0, 1), (2, 1), (1, math.inf), (math.nan, 1)])
def test_invalid_distributions_are_refused(mean: float, variance: float) -> None:
    with pytest.raises(ValueError, match="needs a positive mean"):
        CountDistribution(mean, variance)


@pytest.mark.case("S2-02.4")
@pytest.mark.parametrize("mean", [0.5, 7.4, 60])
@pytest.mark.parametrize("spread", [1, 2.5, 12])
def test_interval_holds_its_share(mean: float, spread: float) -> None:
    forecast = CountDistribution(mean, mean * spread)
    lower, upper = forecast.interval(0.8)
    assert sum(math.exp(forecast.log_probability(count)) for count in range(lower, upper + 1)) >= 0.8
