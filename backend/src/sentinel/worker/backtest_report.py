"""Tests the forecast model on a KEV catalogue file. Needs no database or network."""

from datetime import timedelta
from pathlib import Path

from sentinel.forecasting.backtest import FIRST_TESTED_WEEK, backtest, compare, summarise
from sentinel.forecasting.baseline import MODEL_VERSION, negative_binomial, poisson
from sentinel.forecasting.dataset import count_weeks
from sentinel.forecasting.domain import WEEK
from sentinel.ingestion.adapters.kev import read_catalogue_file


def backtest_report(catalogue: Path) -> str:
    payload, released_on = read_catalogue_file(catalogue)
    dataset = count_weeks((record.value.date_added for record in payload.records), known_on=released_on)
    baseline = backtest(dataset.counts, negative_binomial)
    reference = backtest(dataset.counts, poisson)
    first = dataset.first_week + FIRST_TESTED_WEEK * WEEK
    last = dataset.first_week + len(dataset.counts) * WEEK - timedelta(days=1)

    lines = [
        f"Catalogue {payload.version}, dataset {dataset.sha256[:12]}",
        f"{len(baseline)} weeks tested, {first} to {last}",
        "",
        f"{'model':<24}{'log score':>10}{'mean error':>12}{'80% coverage':>14}",
    ]
    for name, scores in ((MODEL_VERSION, baseline), ("poisson13 (reference)", reference)):
        summary = summarise(scores)
        lines.append(
            f"{name:<24}{summary.log_score:>10.3f}{summary.mean_absolute_error:>12.2f}{summary.coverage:>14.1%}"
        )
    difference = compare(baseline, reference)
    lines += [
        "",
        f"Log score difference {difference.difference:.4f}, "
        f"95% interval {difference.lower:.4f} to {difference.upper:.4f}. Below zero favours the baseline.",
    ]
    return "\n".join(lines)
