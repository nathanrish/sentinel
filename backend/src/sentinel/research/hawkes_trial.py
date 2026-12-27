"""Runs the declared test of the Hawkes models on the baseline's own weeks."""

from collections import Counter
from collections.abc import Callable, Collection, Sequence
from dataclasses import asdict
from datetime import date, timedelta
from functools import partial
from typing import Any

from sentinel.forecasting.backtest import FIRST_TESTED_WEEK, Score, backtest, compare, score, summarise
from sentinel.forecasting.baseline import MODEL_VERSION, WEEKS_IN_BETWEEN, negative_binomial
from sentinel.forecasting.dataset import count_weeks
from sentinel.forecasting.domain import CountDistribution
from sentinel.research.hawkes import DAYS_PER_WEEK, Hawkes, fit, forecast_week

CANDIDATE = "hawkes, negative binomial"
VARIANT = "hawkes, poisson"

type DailyModel = Callable[[Sequence[int]], CountDistribution]
MODELS: dict[str, DailyModel] = {
    CANDIDATE: forecast_week,
    VARIANT: partial(forecast_week, overdispersed=False),
}


def run_trial(
    listed_on: Collection[date], known_on: date, models: dict[str, DailyModel] | None = None
) -> dict[str, Any]:
    """Every figure of the test. The candidate wins if the whole interval lies below zero."""
    weeks = count_weeks(listed_on, known_on)
    by_day = Counter(listed_on)
    daily = [
        by_day[weeks.first_week + timedelta(days=day)] for day in range(len(weeks.counts) * DAYS_PER_WEEK)
    ]
    baseline = backtest(weeks.counts, negative_binomial)
    result: dict[str, Any] = {
        "dataset": weeks.sha256,
        "models": {MODEL_VERSION: asdict(summarise(baseline))},
        "against the baseline": {},
    }
    for name, model in (models or MODELS).items():
        scores = backtest_daily(daily, weeks.counts, model)
        result["models"][name] = asdict(summarise(scores))
        result["against the baseline"][name] = asdict(compare(scores, baseline))
    result["fitted to every week"] = _parameters(fit(daily))
    return result


def backtest_daily(
    daily: Sequence[int], weekly: Sequence[int], model: DailyModel, first_tested: int = FIRST_TESTED_WEEK
) -> list[Score]:
    """As the baseline's backtest, for a model that reads days."""
    return [
        score(model(daily[: (week - WEEKS_IN_BETWEEN) * DAYS_PER_WEEK]), weekly[week])
        for week in range(first_tested, len(weekly))
    ]


def _parameters(model: Hawkes) -> dict[str, Any]:
    return asdict(model) | {"mean delay in days": 1 / model.decay}
