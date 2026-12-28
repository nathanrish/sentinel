"""How often warnings about new CVEs would have come at each threshold, and how often they were right (O3-01).

Result: docs/research/kev-warnings-result.md
"""

from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

import numpy as np

from sentinel.research import experiment
from sentinel.research.dataset import Example
from sentinel.research.evaluation import Vector
from sentinel.research.models import outcomes

MODEL = "logistic"
THRESHOLDS = (0.001, 0.003, 0.005, 0.01, 0.015, 0.02, 0.03, 0.05, 0.1)
_DAYS_PER_WEEK = 7


@dataclass(frozen=True, slots=True)
class Record:
    """What a threshold on the forecast probability would have brought."""

    threshold: float
    warnings: int
    per_week: float
    # Warnings about a CVE that CISA then listed.
    right: int
    # Of the CVEs that CISA listed.
    share_found: float


def past_warnings(
    examples: Sequence[Example],
    first: date = experiment.FIRST_TEST_DAY,
    last: date = experiment.LAST_TEST_DAY,
    processes: int | None = None,
) -> dict[str, Any]:
    """From the forecasts of the declared test, which knew only outcomes from before each month."""
    forecasts = experiment.run(examples, first, last, processes, names=(MODEL,))
    probabilities = forecasts.probabilities["all inputs"][MODEL]
    models = np.array([item.epss_model for item in forecasts.examples])
    periods = {"whole test period": np.ones(len(models), dtype=bool)}
    periods |= {f"EPSS {name}": models == name for name in dict.fromkeys(models.tolist())}
    return {
        period: _records(
            [item for item, wanted in zip(forecasts.examples, chosen, strict=True) if wanted],
            probabilities[chosen],
        )
        for period, chosen in periods.items()
    }


def _records(examples: Sequence[Example], probabilities: Vector) -> dict[str, Any]:
    listed = outcomes(examples) == 1
    weeks = len({item.published_on for item in examples}) / _DAYS_PER_WEEK
    records = []
    for threshold in THRESHOLDS:
        warned = probabilities >= threshold
        right = int(listed[warned].sum())
        count = int(warned.sum())
        records.append(
            asdict(Record(threshold, count, count / weeks, right, right / max(int(listed.sum()), 1)))
        )
    return {"CVEs": len(examples), "listed": int(listed.sum()), "weeks": weeks, "thresholds": records}
