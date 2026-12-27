"""Runs the declared test of KEV within 30 days: refit each month, forecast it, compare with EPSS.

Protocol: docs/research/kev-30-days-protocol.md
"""

from collections.abc import Callable, Collection, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from datetime import date
from functools import partial
from itertools import groupby
from multiprocessing import get_context
from typing import Any

import numpy as np
from threadpoolctl import threadpool_limits

from sentinel.forecasting.listing import Outcome
from sentinel.research import evaluation
from sentinel.research.dataset import Example
from sentinel.research.evaluation import Ranking, Vector, Weeks
from sentinel.research.models import (
    Fit,
    base_rate,
    boosted_trees,
    calibrated_epss,
    known_before,
    logistic,
    outcomes,
    without_exploitation,
)

FIRST_TEST_DAY = date(2025, 7, 1)
LAST_TEST_DAY = date(2026, 11, 24)
SEED = 20261227

BENCHMARK = "EPSS, calibrated"
MODELS: Mapping[str, Fit] = {
    "base rate": base_rate,
    BENCHMARK: calibrated_epss,
    "logistic": logistic,
    "boosted trees": boosted_trees,
    "logistic, without SSVC": without_exploitation(logistic),
    "boosted trees, without SSVC": without_exploitation(boosted_trees),
}
_WITHOUT_RECORD = {
    "issuer": "",
    "cvss_version": "",
    "cvss_vector": "",
    "cvss_score": None,
    "cwe_id": "",
    "references": 0,
    "reference_tags": "",
    "vendor_kev_entries": 0,
    "exploitation": "",
}
# An outage of a source at the time of the forecast. The models were trained with it.
OUTAGES: Mapping[str, Mapping[str, Any]] = {
    "all inputs": {},
    "EPSS missing": {"epss": None},
    "CVE record missing": _WITHOUT_RECORD,
}
_RELIABILITY_EDGES = (0.0003, 0.001, 0.003, 0.01, 0.03, 0.1)


@dataclass(frozen=True, slots=True)
class Forecasts:
    """What each model said about the test CVEs, by outage and model."""

    examples: tuple[Example, ...]
    probabilities: Mapping[str, Mapping[str, Vector]]


def run(
    examples: Sequence[Example],
    first: date = FIRST_TEST_DAY,
    last: date = LAST_TEST_DAY,
    processes: int | None = None,
    names: Collection[str] = tuple(MODELS),
) -> Forecasts:
    tested = [item for item in examples if first <= item.published_on <= last]
    if any(item.outcome is Outcome.PENDING for item in tested):
        raise ValueError("The test period holds CVEs whose outcome is not known yet.")
    months = [
        (known_before(examples, date(*month, 1)), list(items))
        for month, items in groupby(
            tested, key=lambda item: (item.published_on.year, item.published_on.month)
        )
    ]
    # A forked process can wait forever for the threads that scikit-learn started in this one.
    with ProcessPoolExecutor(processes, get_context("spawn")) as pool:
        parts = list(pool.map(partial(_forecast_month, names), *zip(*months, strict=True)))
    return Forecasts(
        tuple(tested),
        {
            outage: {name: np.concatenate([part[outage][name] for part in parts]) for name in names}
            for outage in OUTAGES
        },
    )


def _forecast_month(
    names: Collection[str], train: Sequence[Example], month: Sequence[Example]
) -> dict[str, dict[str, Vector]]:
    # The months already use every core.
    with threadpool_limits(1):
        fitted = {name: MODELS[name](train, SEED) for name in names}
    return {
        outage: {
            name: predict([replace(item, **changes) for item in month]) for name, predict in fitted.items()
        }
        for outage, changes in OUTAGES.items()
    }


def report(forecasts: Forecasts) -> dict[str, Any]:
    """Every figure that the protocol asks for, for the whole test and for each EPSS model."""
    examples = forecasts.examples
    models = [item.epss_model for item in examples]
    parts = {"whole test period": np.ones(len(examples), dtype=bool)}
    parts |= {f"EPSS {name}": np.array([model == name for model in models]) for name in dict.fromkeys(models)}
    return {
        outage: {
            part: _part_report(
                [item for item, wanted in zip(examples, chosen, strict=True) if wanted],
                {name: values[chosen] for name, values in by_model.items()},
            )
            for part, chosen in parts.items()
            # An outage is reported for the whole period.
            if not OUTAGES[outage] or part == "whole test period"
        }
        for outage, by_model in forecasts.probabilities.items()
    }


def _part_report(examples: Sequence[Example], by_model: Mapping[str, Vector]) -> dict[str, Any]:
    truth = outcomes(examples)
    weeks = Weeks([item.published_on for item in examples], SEED)
    benchmark = evaluation.log_losses(truth, by_model[BENCHMARK])
    raw_epss = np.array([item.epss or 0.0 for item in examples])
    return {
        "CVEs": len(examples),
        "listed": int(truth.sum()),
        "ranking by raw EPSS": _ranking(truth, raw_epss, weeks),
        "models": {
            name: {
                "log loss": _estimate(weeks, evaluation.log_losses(truth, values)),
                "log loss minus benchmark": asdict(
                    weeks.difference(evaluation.log_losses(truth, values), benchmark)
                ),
                "Brier score": _estimate(weeks, evaluation.squared_errors(truth, values)),
                "expected": float(values.sum()),
                "calibration": [
                    asdict(item) for item in evaluation.reliability(truth, values, _RELIABILITY_EDGES)
                ],
                "ranking": _ranking(truth, values, weeks),
            }
            for name, values in by_model.items()
        },
    }


def _estimate(weeks: Weeks, losses: Vector) -> dict[str, float]:
    return asdict(weeks.estimate(evaluation.weighted_mean(losses)))


def _ranking(truth: Any, scores: Vector, weeks: Weeks) -> dict[str, Any]:
    ranking = Ranking(truth, scores)
    metrics: dict[str, Callable[[Vector], float]] = {"average precision": ranking.average_precision}
    for share in evaluation.TOP_SHARES:
        metrics[f"precision in the top {share:.1%}"] = ranking.precision_at(share)
        metrics[f"recall in the top {share:.1%}"] = ranking.recall_at(share)
    return {name: asdict(weeks.estimate(metric)) for name, metric in metrics.items()}


def wins(result: Mapping[str, Any], model: str) -> bool:
    """The declared rule: the interval against the benchmark lies fully below zero."""
    difference = result["all inputs"]["whole test period"]["models"][model]["log loss minus benchmark"]
    return bool(difference["upper"] < 0)
