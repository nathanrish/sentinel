from collections.abc import Sequence
from dataclasses import asdict

import pytest
from tests.kev_data import RECORDED

from sentinel.forecasting.backtest import backtest, summarise
from sentinel.forecasting.baseline import MODEL_VERSION, negative_binomial
from sentinel.forecasting.dataset import count_weeks
from sentinel.forecasting.domain import CountDistribution
from sentinel.ingestion.adapters.kev import read_catalogue_file
from sentinel.research.hawkes_trial import run_trial


def baseline_on_days(daily: Sequence[int]) -> CountDistribution:
    return negative_binomial([sum(daily[day : day + 7]) for day in range(0, len(daily), 7)])


@pytest.mark.case("P4-01.2")
def test_models_of_days_get_the_weeks_and_the_metric_of_the_baseline() -> None:
    payload, released_on = read_catalogue_file(RECORDED)
    dates = [record.value.date_added for record in payload.records]

    result = run_trial(dates, released_on, {"baseline on days": baseline_on_days})

    expected = asdict(summarise(backtest(count_weeks(dates, released_on).counts, negative_binomial)))
    assert expected["weeks"] == 103
    assert result["models"] == {MODEL_VERSION: expected, "baseline on days": expected}
    # The same forecasts differ by nothing, so the days hold neither more nor less than the weeks.
    assert result["against the baseline"]["baseline on days"]["difference"] == 0
