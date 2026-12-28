"""The past warnings of a threshold are counted from forecasts that did not know the outcomes."""

from collections.abc import Iterable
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


@pytest.mark.case("O5-01.6")
def test_past_reading_lists_follow_the_rule_of_the_application() -> None:
    examples = simulate(date(2025, 1, 1), 180, 60, informative=True)
    forecasts = experiment.run(examples, FIRST, LAST, 1, names=(MODEL,))
    tested = forecasts.examples

    found = past_warnings(examples, FIRST, LAST, processes=1)["whole test period"]["reading list"]

    def on_lists(scores: Iterable[float]) -> int:
        """Listed CVEs among the first three of the 60 of each day."""
        ranked = sorted(zip(tested, scores, strict=True), key=lambda pair: (-pair[1], pair[0].cve_id))
        days = {item.published_on for item in tested}
        return sum(
            item.outcome == "listed"
            for day in days
            for item, _ in [pair for pair in ranked if pair[0].published_on == day][:3]
        )

    assert found["CVEs a day"] == 3
    assert found["found"] == on_lists(forecasts.probabilities["all inputs"][MODEL])
    assert found["found by raw EPSS"] == on_lists(item.epss or 0.0 for item in tested)
    assert found["share found"]["lower"] <= found["share found"]["value"] <= found["share found"]["upper"]
