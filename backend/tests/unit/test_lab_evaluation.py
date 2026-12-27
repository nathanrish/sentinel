import csv
import io
from collections.abc import Mapping
from dataclasses import replace
from datetime import date, timedelta
from typing import Any

import pytest
from pydantic import ValidationError
from tests.lab_data import FIRST_TEST_DAY, PROTOCOL, SECOND_REFIT, challenge, protocol

from sentinel.lab.domain import ChallengeError, Protocol
from sentinel.lab.evaluation import Verdict, evaluate
from sentinel.lab.sandbox import Ending, Limits, Run


class Answers:
    """Stands in for the sandbox: forecasts an input, or prints what it is told."""

    def __init__(
        self, column: str = "signal", output: str | None = None, ending: Ending = Ending.FINISHED
    ) -> None:
        self.files: list[Mapping[str, bytes]] = []
        self._column, self._output, self._ending = column, output, ending

    def run(
        self, program: str, files: Mapping[str, bytes] | None = None, limits: Limits | None = None
    ) -> Run:
        given = files or {}
        self.files.append(given)
        rows = csv.DictReader(io.StringIO(given["test.csv"].decode()))
        output = "row,probability\n" + "".join(f"{row['row']},{row[self._column]}\n" for row in rows)
        return Run(self._ending, 0, 1.0, self._output or output, "Oh no", "sha256:1", limits or Limits())


@pytest.mark.case("L4-01.3")
def test_a_better_candidate_passes_and_a_weak_one_does_not() -> None:
    good = evaluate(Answers("signal"), "x", challenge(), PROTOCOL)
    assert good.verdict is Verdict.ACCEPTED
    assert 0 < good.metrics["gain_lower"] < good.metrics["gain"] < good.metrics["gain_upper"]
    assert good.metrics["gain"] == pytest.approx(good.metrics["baseline"] - good.metrics["candidate"])

    weak = evaluate(Answers("noise"), "x", challenge(), PROTOCOL)
    assert (weak.verdict, weak.metrics["gain"] < 0) == (Verdict.NOT_BETTER, True)


@pytest.mark.case("L4-01.3")
def test_the_declared_criterion_and_baseline_decide() -> None:
    demanding = Protocol.model_validate(protocol(failure_criterion={"minimum_gain": 0.5, "confidence": 0.95}))
    assert evaluate(Answers(), "x", challenge(), demanding).verdict is Verdict.NOT_BETTER
    # Nothing is better than itself.
    same = Protocol.model_validate(protocol(baseline={"kind": "input", "name": "signal"}, metric="brier"))
    found = evaluate(Answers(), "x", challenge(), same)
    assert (found.verdict, found.metrics["gain"]) == (Verdict.NOT_BETTER, 0)


@pytest.mark.case("L4-01.4")
def test_each_attempt_on_the_same_outcomes_makes_it_harder() -> None:
    first, hundredth = (
        evaluate(Answers(), "x", challenge(), PROTOCOL, attempt=number) for number in (1, 100)
    )
    assert hundredth.metrics["gain"] == first.metrics["gain"]
    assert hundredth.metrics["gain_lower"] < first.metrics["gain_lower"]


@pytest.mark.case("L4-01.1")
def test_the_candidate_gets_neither_outcomes_nor_identifiers() -> None:
    runner = Answers()
    given = challenge()
    evaluate(runner, "x", given, PROTOCOL)
    first, second = sorted(runner.files, key=lambda files: len(files["train.csv"]))
    assert set(first) == {"train.csv", "test.csv"}
    train, test = (list(csv.DictReader(io.StringIO(content.decode()))) for content in first.values())
    assert set(train[0]) == {"row", "signal", "noise", "outcome"}
    assert set(test[0]) == {"row", "signal", "noise"}
    assert b"CVE-" not in b"".join((*first.values(), *second.values()))
    # The order is not that of the dates either.
    in_order = [case.inputs["noise"] for case in given.rounds()[0].test]
    given_order = [row["noise"] for row in test]
    assert given_order != in_order
    assert sorted(given_order) == sorted(in_order)


def late_input(case: dict[str, Any]) -> None:
    case["inputs"]["listed"] = str(int(case["outcome"]))
    case["known_on"]["listed"] = case["cutoff"] + timedelta(days=30)


@pytest.mark.case("L4-01.2")
def test_an_input_from_the_future_is_refused_before_the_program_runs() -> None:
    found = evaluate(Answers("listed"), "x", challenge(late_input), PROTOCOL)
    assert (found.verdict, found.runs, found.metrics) == (Verdict.LEAKAGE, (), {})
    assert found.reason == "known only after the forecast: listed"


@pytest.mark.case("L4-01.2")
def test_a_refit_learns_only_from_outcomes_known_before_it() -> None:
    first, second = challenge().rounds()
    assert max(case.outcome_known_on for case in first.train) < FIRST_TEST_DAY
    # The second also learns from the first test cases, but not from those of its last month.
    assert (
        SECOND_REFIT - timedelta(days=3) < max(case.outcome_known_on for case in second.train) < SECOND_REFIT
    )
    assert {case.id for case in second.train} & {case.id for case in first.test}
    assert not {case.id for case in second.train} & {case.id for case in second.test}
    assert max(case.cutoff for case in first.test) < SECOND_REFIT <= min(case.cutoff for case in second.test)


@pytest.mark.case("L4-01.3")
@pytest.mark.parametrize(
    ("runner", "reason"),
    [
        (Answers(ending=Ending.TIMED_OUT), "timed_out: Oh no"),
        (Answers(output="hello"), "must print a table"),
        (Answers(output="row,probability\n0,0.5\n"), "not those of the test cases"),
        (Answers(output="row,probability\n0,0.5\n0,0.6\n"), "answered twice"),
        (Answers(output="row,probability\n0,1.5\n"), "'1.5' is not a probability"),
        (Answers(output="row,probability\n0,nan\n"), "'nan' is not a probability"),
        (Answers(output="row,probability\n0\n"), "None is not a probability"),
    ],
)
def test_an_unusable_answer_is_no_result(runner: Answers, reason: str) -> None:
    found = evaluate(runner, "x", challenge(), PROTOCOL)
    assert (found.verdict, found.metrics) == (Verdict.BROKEN, {})
    assert reason in found.reason


@pytest.mark.case("L2-01.1")
@pytest.mark.parametrize(
    "missing", ["metric", "baseline", "failure_criterion", "tolerance", "seed", "question"]
)
def test_an_incomplete_protocol_is_refused(missing: str) -> None:
    given = protocol()
    del given[missing]
    with pytest.raises(ValidationError, match=missing):
        Protocol.model_validate(given)


@pytest.mark.case("L4-01.1")
def test_unusable_cases_are_refused() -> None:
    given = challenge()
    for changes, problem in (
        ({"refits": (FIRST_TEST_DAY,), "last_day": FIRST_TEST_DAY + timedelta(days=30)}, "10 weeks"),
        ({"refits": ()}, "in order"),
        ({"refits": given.refits[::-1]}, "in order"),
        ({"refits": (date(2025, 1, 6),)}, "to learn from"),
        ({"cases": (*given.cases, given.cases[-1])}, "there twice"),
        ({"cases": (replace(given.cases[0], known_on={}), *given.cases[1:])}, "same inputs"),
    ):
        with pytest.raises(ChallengeError, match=problem):
            replace(given, **changes)
    unknown = Protocol.model_validate(protocol(baseline={"kind": "input", "name": "epss"}))
    with pytest.raises(ChallengeError, match="not among the inputs"):
        evaluate(Answers(), "x", given, unknown)
