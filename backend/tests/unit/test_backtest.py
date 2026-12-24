import random

import pytest

from sentinel.forecasting.backtest import Score, compare, rolling_forecasts
from sentinel.forecasting.baseline import WEEKS_IN_BETWEEN, negative_binomial

SERIES = [random.Random(week).randrange(15) for week in range(120)]  # noqa: S311


@pytest.mark.case("S2-03.1")
def test_later_values_do_not_reach_earlier_forecasts() -> None:
    changed_from = 90
    changed = SERIES[:changed_from] + [count + 50 for count in SERIES[changed_from:]]
    first_tested = 60
    before = rolling_forecasts(SERIES, negative_binomial, first_tested)
    after = rolling_forecasts(changed, negative_binomial, first_tested)
    # The first changed week and the one after it are both forecast without seeing the change.
    unaffected = changed_from + WEEKS_IN_BETWEEN + 1 - first_tested
    assert before[:unaffected] == after[:unaffected]
    assert before[unaffected] != after[unaffected]


@pytest.mark.case("S2-03.3")
def test_comparison_gives_an_interval_on_the_difference() -> None:
    noise = random.Random(1)  # noqa: S311
    reference = [Score(noise.gauss(3, 0.5), 0, True) for _ in range(200)]
    better = [Score(item.log_score - 0.2 + noise.gauss(0, 0.1), 0, True) for item in reference]
    result = compare(better, reference)
    assert result.lower < result.difference < result.upper < 0
    assert result.difference == pytest.approx(-0.2, abs=0.03)

    same = compare(reference, reference)
    assert (same.lower, same.difference, same.upper) == (0, 0, 0)
