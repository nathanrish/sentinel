from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from tests.lab_data import GOOD, PROTOCOL, WEAK, challenge, protocol

from sentinel.lab.domain import Author, AuthorKind, ChallengeError, Protocol
from sentinel.lab.evaluation import Verdict
from sentinel.lab.experiments import Candidate, ExperimentError, Laboratory, find, list_all
from sentinel.lab.sandbox import Sandbox
from sentinel.platform.db import SessionFactory

NOW = datetime(2026, 12, 27, 12, tzinfo=UTC)
TITLE = "Shares by signal"
AGENT = Author(name="proposer/1", kind=AuthorKind.AGENT, knows_until=date(2025, 6, 30))


@pytest.fixture
def laboratory(sandbox: Sandbox, session_factory: SessionFactory) -> Laboratory:
    return Laboratory(session_factory, sandbox)


def candidate(program: str, **changes: Any) -> Candidate:
    return Candidate(TITLE, AGENT, Protocol.model_validate(protocol(**changes)), program)


@pytest.mark.case("L2-01.3")
def test_a_repeated_experiment_gives_the_same_metrics(
    laboratory: Laboratory, session_factory: SessionFactory
) -> None:
    first = laboratory.submit(candidate(GOOD), challenge(), NOW)
    assert first.runs[0].verdict is Verdict.ACCEPTED, first.runs[0].reason
    repeated = laboratory.repeat(first.id, challenge(), NOW + timedelta(hours=1))
    one, two = repeated.runs
    assert (one.reproduced, two.reproduced, two.metrics) == (None, True, one.metrics)
    assert len(one.rounds) == len(two.rounds) == 2
    for before, after in zip(one.rounds, two.rounds, strict=True):
        assert before["output_sha256"] == after["output_sha256"]
        assert before["image"].startswith("sha256:")
        assert "output" not in before

    other = challenge(lambda case: case.update(outcome=False))
    with pytest.raises(ExperimentError, match="not the data"):
        laboratory.repeat(first.id, other, NOW)
    with session_factory() as session:
        assert find(session, first.id) == repeated


@pytest.mark.case("L2-01.3")
def test_a_program_that_draws_lots_is_not_reproduced(laboratory: Laboratory) -> None:
    lots = """
import csv, random
print("row,probability")
for row in csv.DictReader(open("test.csv")):
    print(row["row"], random.random(), sep=",")
"""
    first = laboratory.submit(candidate(lots), challenge(), NOW)
    assert laboratory.repeat(first.id, challenge(), NOW).runs[1].reproduced is False
    tolerant = laboratory.submit(candidate(lots, tolerance=10), challenge(), NOW)
    assert laboratory.repeat(tolerant.id, challenge(), NOW).runs[1].reproduced is True


@pytest.mark.case("L4-01.3")
@pytest.mark.case("L4-01.4")
def test_a_weak_model_is_rejected_and_recorded(
    laboratory: Laboratory, session_factory: SessionFactory
) -> None:
    weak = laboratory.submit(candidate(WEAK), challenge(), NOW)
    broken = laboratory.submit(candidate("raise ValueError"), challenge(), NOW + timedelta(hours=1))
    assert [item.runs[0].verdict for item in (weak, broken)] == [Verdict.NOT_BETTER, Verdict.BROKEN]
    assert "ValueError" in broken.runs[0].reason
    assert (weak.attempt, broken.attempt, weak.author) == (1, 2, AGENT)
    with session_factory() as session:
        assert list_all(session) == [broken, weak]


@pytest.mark.case("L4-01.2")
def test_a_leaking_model_is_rejected_and_recorded(
    laboratory: Laboratory, session_factory: SessionFactory
) -> None:
    def late(case: dict[str, Any]) -> None:
        case["inputs"]["listed"] = str(int(case["outcome"]))
        case["known_on"]["listed"] = case["outcome_known_on"]

    # This program would forecast every outcome without an error.
    leaking = laboratory.submit(candidate(GOOD.replace("signal", "listed")), challenge(late), NOW)
    assert (leaking.runs[0].verdict, leaking.runs[0].rounds) == (Verdict.LEAKAGE, [])
    with session_factory() as session:
        assert find(session, leaking.id) == leaking


@pytest.mark.case("L4-01.1")
def test_a_program_that_looks_for_the_outcomes_finds_none(laboratory: Laboratory) -> None:
    curious = """
import csv, glob, sys
print(sorted(glob.glob("/work/**", recursive=True)), file=sys.stderr)
print(glob.glob("/tmp/*") + glob.glob("/home/*") + glob.glob("/mnt/*"), file=sys.stderr)
print(next(csv.reader(open("test.csv"))), file=sys.stderr)
open("test.csv", "w")
"""
    found = laboratory.submit(candidate(curious), challenge(), NOW).runs[0]
    assert found.verdict is Verdict.BROKEN
    assert "['/work/', '/work/main.py', '/work/test.csv', '/work/train.csv']\n[]" in found.reason
    assert "['row', 'noise', 'signal']" in found.reason
    assert "Read-only file system" in found.reason


@pytest.mark.case("L2-01.1")
@pytest.mark.case("L6-01.6")
def test_an_unusable_submission_leaves_no_record(
    laboratory: Laboratory, session_factory: SessionFactory
) -> None:
    with pytest.raises(ExperimentError, match="characters"):
        laboratory.submit(candidate(" "), challenge(), NOW)
    for title in (" ", "x" * 81):
        with pytest.raises(ExperimentError, match="title"):
            laboratory.submit(Candidate(title, AGENT, PROTOCOL, GOOD), challenge(), NOW)
    with pytest.raises(ChallengeError, match="not among the inputs"):
        laboratory.submit(candidate(GOOD, baseline={"kind": "input", "name": "epss"}), challenge(), NOW)
    with session_factory() as session:
        assert list_all(session) == []


@pytest.mark.case("L2-01.2")
def test_a_record_cannot_be_edited(laboratory: Laboratory, session_factory: SessionFactory) -> None:
    laboratory.submit(Candidate(TITLE, AGENT, PROTOCOL, WEAK), challenge(), NOW)
    for change in (
        "UPDATE experiment_runs SET verdict = 'accepted'",
        "DELETE FROM experiment_runs",
        "UPDATE experiments SET program = 'x'",
        "DELETE FROM experiments",
    ):
        with pytest.raises(DBAPIError, match="append-only"), session_factory.begin() as session:
            session.execute(text(change))
