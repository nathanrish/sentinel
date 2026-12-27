import csv
import io
from collections.abc import Mapping
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from threading import Lock

import pytest
from tests.research_data import simulate

from sentinel.forecasting.listing import Outcome
from sentinel.lab.domain import Protocol
from sentinel.lab.evaluation import Verdict, evaluate
from sentinel.lab.sandbox import Ending, Limits, Run
from sentinel.research.candidates import calibrated_epss, logistic
from sentinel.research.lab import kev_challenge

FIRST, LAST = date(2025, 5, 1), date(2025, 7, 31)
DECLARED = Path(__file__).parents[3] / "docs/research/lab/kev-30-days.json"
PROGRAMS = {"logistic": logistic.main, "calibrated EPSS": calibrated_epss.main}


class InProcess:
    """Runs the candidates here. The sandbox has tests of its own."""

    def __init__(
        self, directory: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        self._directory, self._capsys = directory, capsys
        # The evaluator starts several at once, and here they share one directory.
        self._turn = Lock()
        monkeypatch.chdir(directory)

    def run(
        self, program: str, files: Mapping[str, bytes] | None = None, limits: Limits | None = None
    ) -> Run:
        with self._turn:
            for name, content in (files or {}).items():
                (self._directory / name).write_bytes(content)
            PROGRAMS[program]()
            output = self._capsys.readouterr().out
        return Run(Ending.FINISHED, 0, 1.0, output, "", "none", limits or Limits())


@pytest.mark.case("L4-01.2")
def test_the_kev_question_is_asked_anew_each_month() -> None:
    examples = simulate(date(2025, 1, 1), 240, 5, informative=True)
    challenge = kev_challenge(examples, FIRST, LAST)
    challenge.refuse_leakage()
    assert challenge.refits == (date(2025, 5, 2), date(2025, 6, 2), date(2025, 7, 2))
    published = {item.cve_id: item.published_on for item in examples}
    for given, start in zip(challenge.rounds(), (5, 6, 7), strict=True):
        assert {published[case.id].month for case in given.test} == {start}
        assert max(published[case.id] for case in given.train) == date(2025, start, 1) - timedelta(days=31)
    # Neither the identifier nor the date is an input.
    assert {"cve_id", "published_on", "outcome"}.isdisjoint(challenge.inputs)

    pending = [*examples[:-1], replace(examples[-1], outcome=Outcome.PENDING, published_on=LAST)]
    with pytest.raises(ValueError, match="not known yet"):
        kev_challenge(pending, FIRST, LAST)


@pytest.mark.case("L4-01.3")
@pytest.mark.parametrize("program", PROGRAMS)
def test_the_candidates_answer_every_case(
    program: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    examples = simulate(date(2025, 1, 1), 240, 20, informative=True)
    protocol = Protocol.model_validate_json(DECLARED.read_bytes())
    runner = InProcess(tmp_path, monkeypatch, capsys)
    found = evaluate(runner, program, kev_challenge(examples, FIRST, LAST), protocol)
    assert found.verdict in {Verdict.ACCEPTED, Verdict.NOT_BETTER}, found.reason
    rows = list(csv.DictReader(io.StringIO(found.runs[-1].output)))
    assert len(rows) == 31 * 20
