"""Training sees only what was known, and the evaluation decides by the declared rule."""

import math
from dataclasses import replace
from datetime import date

import numpy as np
import pytest
from tests.research_data import simulate

from sentinel.forecasting.listing import Outcome, outcome_known_on
from sentinel.research import experiment
from sentinel.research.dataset import Example
from sentinel.research.evaluation import Ranking, Weeks, log_losses, reliability
from sentinel.research.models import (
    boosted_trees,
    calibrated_epss,
    complete_days,
    export_logistic,
    known_before,
    logistic,
    outcomes,
    without_exploitation,
)

START = date(2025, 1, 1)
TEST_START = date(2025, 5, 1)


@pytest.fixture(scope="module")
def examples() -> list[Example]:
    return simulate(START, 180, 60, informative=True)


@pytest.fixture(scope="module")
def result(examples: list[Example]) -> dict:
    return experiment.report(experiment.run(examples, TEST_START, date(2025, 6, 29), processes=2))


@pytest.mark.case("P3-01.1")
@pytest.mark.parametrize("fit", [logistic, boosted_trees])
def test_training_twice_gives_the_same_predictions(fit, examples: list[Example]) -> None:
    train, test = examples[:6000], examples[6000:7000]

    assert np.array_equal(fit(train, 7)(test), fit(train, 7)(test))


@pytest.mark.case("P3-01.4")
def test_only_known_outcomes_are_used(examples: list[Example]) -> None:
    train = known_before(examples, TEST_START)

    assert max(outcome_known_on(item.published_on) for item in train) == TEST_START
    pending = [replace(item, outcome=Outcome.PENDING) for item in train]
    assert known_before(pending, TEST_START) == []


def test_later_outcomes_do_not_change_a_forecast(examples: list[Example]) -> None:
    unknown_in_may = [
        replace(item, outcome=Outcome.LISTED) if outcome_known_on(item.published_on) > TEST_START else item
        for item in examples
    ]
    may = (TEST_START, date(2025, 5, 31))

    first = experiment.run(examples, *may, processes=1).probabilities["all inputs"]
    second = experiment.run(unknown_in_may, *may, processes=1).probabilities["all inputs"]

    assert all(np.array_equal(first[name], second[name]) for name in experiment.MODELS)


def test_pending_outcomes_cannot_be_tested(examples: list[Example]) -> None:
    pending = [*examples[:-1], replace(examples[-1], outcome=Outcome.PENDING)]

    with pytest.raises(ValueError, match="not known yet"):
        experiment.run(pending, TEST_START, date(2025, 12, 31))


@pytest.mark.case("P3-01.2")
def test_every_metric_has_an_interval(result: dict) -> None:
    models = result["all inputs"]["whole test period"]["models"]

    for name in experiment.MODELS:
        ranking = models[name]["ranking"]
        assert {"average precision", "precision in the top 1.0%", "recall in the top 1.0%"} <= ranking.keys()
        for estimate in (models[name]["log loss"], models[name]["Brier score"], *ranking.values()):
            assert estimate["lower"] <= estimate["value"] <= estimate["upper"]
        assert sum(group["count"] for group in models[name]["calibration"]) == 60 * 60


@pytest.mark.case("P3-01.3")
def test_missing_inputs_are_reported(result: dict) -> None:
    whole = {outage: parts["whole test period"]["models"] for outage, parts in result.items()}

    assert whole.keys() == {"all inputs", "EPSS missing", "CVE record missing"}
    assert (
        whole["CVE record missing"]["logistic"]["log loss"]["value"]
        > whole["all inputs"]["logistic"]["log loss"]["value"]
    )
    # The benchmark does not read the record.
    assert whole["CVE record missing"][experiment.BENCHMARK] == whole["all inputs"][experiment.BENCHMARK]


@pytest.mark.case("P3-01.5")
def test_a_real_signal_wins_and_its_absence_does_not(result: dict) -> None:
    assert experiment.wins(result, "logistic")
    assert experiment.wins(result, "boosted trees")
    # In this simulation, only CISA's assessment knows more than EPSS.
    assert not experiment.wins(result, "logistic, without SSVC")
    assert not experiment.wins(result, "boosted trees, without SSVC")
    assert not experiment.wins(result, experiment.BENCHMARK)


def test_blind_model_ignores_the_assessment(examples: list[Example]) -> None:
    predict = without_exploitation(logistic)(examples[:6000], 7)
    item = examples[7000]

    assert np.ptp(predict([replace(item, exploitation=text) for text in ("active", "none")])) == 0


@pytest.mark.case("P2-01.2")
def test_raw_epss_is_ranked_and_calibrated_epss_is_scored(result: dict) -> None:
    whole = result["all inputs"]["whole test period"]

    # Raw EPSS has another horizon, so its probabilities are never scored.
    assert whole["ranking by raw EPSS"].keys() == whole["models"][experiment.BENCHMARK]["ranking"].keys()
    assert "log loss" not in whole["ranking by raw EPSS"]
    assert whole["models"][experiment.BENCHMARK]["expected"] == pytest.approx(whole["listed"], rel=0.5)


@pytest.mark.case("P2-01.3")
def test_results_are_split_where_epss_changed_its_model(result: dict) -> None:
    parts = result["all inputs"]

    assert parts.keys() == {"whole test period", "EPSS v4", "EPSS v5"}
    assert parts["EPSS v4"]["CVEs"] + parts["EPSS v5"]["CVEs"] == parts["whole test period"]["CVEs"]


def test_calibration_keeps_the_order_of_epss(examples: list[Example]) -> None:
    predicted = calibrated_epss(examples[:6000], 7)(examples[6000:6500])
    epss = np.array([item.epss for item in examples[6000:6500]])

    assert np.all(np.diff(predicted[np.argsort(epss)]) >= 0)


def test_ranking_metrics_match_a_count_by_hand() -> None:
    truth = np.array([1, 0, 1, 0, 0])
    ranking = Ranking(truth, np.array([0.9, 0.8, 0.7, 0.2, 0.1]))
    once = np.ones(5)

    assert ranking.average_precision(once) == pytest.approx((1 + 2 / 3) / 2)
    assert ranking.recall_at(0.2)(once) == 0.5
    assert ranking.precision_at(0.4)(once) == 0.5


def test_equal_scores_share_their_place() -> None:
    once = np.ones(4)
    ranking = Ranking(np.array([1, 0, 0, 0]), np.zeros(4))

    assert ranking.average_precision(once) == 0.25
    assert ranking.recall_at(0.5)(once) == 0.5


def test_interval_resamples_whole_weeks() -> None:
    """Seven CVEs of one week say no more than one."""
    days = [date(2025, 1, 6)] * 7 + [date(2025, 1, 13)]
    losses = np.array([1.0] * 7 + [0.0])

    estimate = Weeks(days, 1).difference(losses, np.zeros(8))

    assert (estimate.lower, estimate.upper) == (0.0, 1.0)


def test_log_loss_and_reliability() -> None:
    truth, predicted = np.array([1, 0, 0]), np.array([0.5, 0.5, 0.001])

    assert log_losses(truth, predicted)[0] == pytest.approx(math.log(2))
    low, high = reliability(truth, predicted, [0.01])
    assert (low.count, high.count, high.observed) == (1, 2, 0.5)


def test_simulation_has_both_outcomes(examples: list[Example]) -> None:
    assert 0 < outcomes(examples).sum() < len(examples)


@pytest.mark.case("P1-02.1")
def test_exported_model_gives_the_same_probabilities(examples: list[Example]) -> None:
    train, test = examples[:6000], [*examples[6000:6300], replace(examples[6300], epss=None, issuer="new")]

    model = export_logistic(train, "test/1", "0" * 64)

    assert [model.probability(item) for item in test] == pytest.approx(logistic(train, 7)(test), rel=1e-9)
    assert [model.benchmark(item) for item in test] == pytest.approx(
        calibrated_epss(train, 7)(test), rel=1e-9
    )
    assert model.base_rate == outcomes(train).mean()


def test_days_with_open_outcomes_are_not_trained_on(examples: list[Example]) -> None:
    """A listed CVE of such a day has its outcome early, and its neighbours do not."""
    listed, pending = examples[100], examples[101]
    assert listed.published_on == pending.published_on
    early = [
        *examples[:60],
        replace(listed, outcome=Outcome.LISTED),
        replace(pending, outcome=Outcome.PENDING),
    ]

    assert complete_days(early) == examples[:60]
