from collections.abc import Sequence
from dataclasses import asdict

import pytest
from tests.kev_data import RECORDED

from sentinel.forecasting.backtest import backtest, summarise
from sentinel.forecasting.baseline import negative_binomial
from sentinel.forecasting.dataset import count_weeks
from sentinel.forecasting.domain import CountDistribution
from sentinel.ingestion.adapters.kev import read_catalogue_file
from sentinel.research import stacking


def baseline_on_days(daily: Sequence[int]) -> CountDistribution:
    return negative_binomial([sum(daily[day : day + 7]) for day in range(0, len(daily), 7)])


@pytest.mark.case("O1-01.3")
def test_combinations_get_the_weeks_and_the_metric_of_the_baseline(monkeypatch: pytest.MonkeyPatch) -> None:
    payload, released_on = read_catalogue_file(RECORDED)
    dates = [record.value.date_added for record in payload.records]
    # Fitting the real model takes long, and says nothing about the weeks.
    monkeypatch.setattr(stacking, "forecast_week", baseline_on_days)

    result = stacking.run_stacking_trial(dates, released_on)

    expected = asdict(summarise(backtest(count_weeks(dates, released_on).counts, negative_binomial)))
    assert expected["weeks"] == 103
    assert result["models"][stacking.BASELINE] == result["models"]["hawkes"] == expected
    assert {model["weeks"] for model in result["models"].values()} == {103}
    assert sum(result["last weights"].values()) == pytest.approx(1)
