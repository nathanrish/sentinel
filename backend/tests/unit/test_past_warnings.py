"""The past warnings of a threshold are counted from forecasts that did not know the outcomes."""

from datetime import date

import pytest
from tests.research_data import simulate

from sentinel.research import experiment
from sentinel.research.past_warnings import MODEL, THRESHOLDS, past_warnings

FIRST, LAST = date(2025, 5, 1), date(2025, 5, 31)


@pytest.mark.case("O3-01.1")
def test_past_warnings_are_counted_at_each_threshold() -> None:
    examples = simulate(date(2025, 1, 1), 180, 60, informative=True)
    forecasts = experiment.run(examples, FIRST, LAST, 1, names=(MODEL,))
    forecast = list(zip(forecasts.examples, forecasts.probabilities["all inputs"][MODEL], strict=True))

    found = past_warnings(examples, FIRST, LAST, processes=1)["whole test period"]

    listed = sum(item.outcome == "listed" for item, _ in forecast)
    assert found["listed"] == listed > 0
    assert [record["threshold"] for record in found["thresholds"]] == list(THRESHOLDS)
    for record in found["thresholds"]:
        warned = [item for item, probability in forecast if probability >= record["threshold"]]
        right = sum(item.outcome == "listed" for item in warned)
        assert (record["warnings"], record["right"]) == (len(warned), right)
        assert record["per_week"] == pytest.approx(len(warned) / 31 * 7)
        assert record["share_found"] == pytest.approx(right / listed)
    assert found["thresholds"][0]["warnings"] > found["thresholds"][-1]["warnings"]
