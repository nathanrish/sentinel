"""What the past forecasts for new CVEs would have brought: warnings (O3-01) and daily reading lists (O5-01).

Results: docs/research/kev-warnings-result.md and docs/research/kev-reading-list-result.md
"""

from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

import numpy as np

from sentinel.forecasting.reading_list import SHARE, first_to_read
from sentinel.research import experiment
from sentinel.research.dataset import Example
from sentinel.research.evaluation import Vector, Weeks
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
    lists = _on_reading_lists(forecasts.examples, probabilities)
    by_epss = _on_reading_lists(forecasts.examples, [item.epss or 0.0 for item in forecasts.examples])
    models = np.array([item.epss_model for item in forecasts.examples])
    periods = {"whole test period": np.ones(len(models), dtype=bool)}
    periods |= {f"EPSS {name}": models == name for name in dict.fromkeys(models.tolist())}
    return {
        period: _records(
            [item for item, wanted in zip(forecasts.examples, chosen, strict=True) if wanted],
            probabilities[chosen],
        )
        | {
            "reading list": _reading_list(
                [item for item, wanted in zip(forecasts.examples, chosen, strict=True) if wanted],
                lists[chosen],
                by_epss[chosen],
            )
        }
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


def _on_reading_lists(examples: Sequence[Example], scores: Iterable[float]) -> Vector:
    """1 for each CVE that is on the list of its day, by the rule of the application."""
    days: dict[date, dict[str, float]] = defaultdict(dict)
    for item, score in zip(examples, scores, strict=True):
        days[item.published_on][item.cve_id] = float(score)
    chosen = {(day, cve_id) for day, by_id in days.items() for cve_id in first_to_read(by_id)}
    return np.array([(item.published_on, item.cve_id) in chosen for item in examples], dtype=np.float64)


def _reading_list(examples: Sequence[Example], by_model: Vector, by_epss: Vector) -> dict[str, Any]:
    listed = outcomes(examples).astype(np.float64)
    weeks = Weeks([item.published_on for item in examples], experiment.SEED)

    def share_found(chosen: Vector) -> Callable[[Vector], float]:
        return lambda weights: float((weights * chosen * listed).sum() / max((weights * listed).sum(), 1.0))

    model, epss = share_found(by_model), share_found(by_epss)
    return {
        "share of each day": SHARE,
        "CVEs a day": float(by_model.sum()) / len({item.published_on for item in examples}),
        "found": int((by_model * listed).sum()),
        "found by raw EPSS": int((by_epss * listed).sum()),
        "share found": asdict(weeks.estimate(model)),
        "share found by raw EPSS": asdict(weeks.estimate(epss)),
        "difference": asdict(weeks.estimate(lambda weights: model(weights) - epss(weights))),
    }
