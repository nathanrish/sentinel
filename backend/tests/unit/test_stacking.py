import math

import pytest

from sentinel.forecasting.domain import CountDistribution
from sentinel.research.stacking import Pool, stack, stacking_weights

LOW, HIGH = CountDistribution(3, 4), CountDistribution(12, 15)


@pytest.mark.case("O1-01.1")
def test_weights_know_only_weeks_that_were_over() -> None:
    counts = [3, 2, 4, 3, 12, 13, 11, 12]
    members = {"low": [LOW] * len(counts), "high": [HIGH] * len(counts)}
    pools = stack(members, counts, first_member_week=0, first_tested=4)
    # The week before the target is not over when a forecast is issued.
    for tested, pool in enumerate(pools, start=4):
        changed = [*counts[: tested - 1], *([0] * (len(counts) - tested + 1))]
        again = stack(members, changed, first_member_week=0, first_tested=4)
        assert again[tested - 4].weights == pool.weights
    assert pools[0].weights[0] > 0.99
    assert pools[1].weights == pytest.approx(pools[0].weights, abs=0.01)
    assert pools[-1].weights[1] > 0.2


@pytest.mark.case("O1-01.1")
def test_weights_give_the_best_log_score() -> None:
    said = [[LOW.log_probability(count), HIGH.log_probability(count)] for count in (2, 3, 4, 7, 12)]

    def log_score(weight: float) -> float:
        return sum(-math.log(weight * math.exp(low) + (1 - weight) * math.exp(high)) for low, high in said)

    best = min(range(1, 1000), key=lambda number: log_score(number / 1000)) / 1000
    weights = stacking_weights(said)
    assert weights[0] == pytest.approx(best, abs=0.002)
    assert sum(weights) == pytest.approx(1)


@pytest.mark.case("O1-01.1")
def test_a_pool_of_one_is_that_one() -> None:
    pool = Pool((LOW, HIGH), (1, 0))
    assert (pool.mean, pool.quantile(0.9)) == (3, LOW.quantile(0.9))
    assert pool.score(5).log_score == pytest.approx(-LOW.log_probability(5))
    assert sum(Pool((LOW, HIGH), (0.4, 0.6)).probability(count) for count in range(200)) == pytest.approx(1)
