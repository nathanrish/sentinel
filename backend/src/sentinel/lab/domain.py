"""What an experiment declares before it runs, and the cases that it is tested on (ADR-040)."""

import csv
import hashlib
import io
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from random import Random
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]

ROW = "row"
OUTCOME = "outcome"
# With fewer weeks, an interval over weeks says little.
MIN_TEST_WEEKS = 10


class LeakageError(Exception):
    """The candidate would see something that nobody knew at the time of the forecast."""


class ChallengeError(ValueError):
    """The cases cannot be used for a test."""


class _Declared(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Metric(StrEnum):
    # The lower, the better.
    LOG_LOSS = "log_loss"
    BRIER = "brier"


class BaseRate(_Declared):
    """How often the outcome followed in the training cases."""

    kind: Literal["base_rate"] = "base_rate"


class InputValue(_Declared):
    """An input that is a probability itself, such as an EPSS score."""

    kind: Literal["input"] = "input"
    name: Text


class FailureCriterion(_Declared):
    """The candidate fails unless the whole interval of its gain over the baseline lies above the minimum."""

    minimum_gain: Annotated[float, Field(ge=0)]
    confidence: Annotated[float, Field(ge=0.8, lt=1)]


class Protocol(_Declared):
    """Fixed before the first run."""

    question: Text
    metric: Metric
    baseline: Annotated[BaseRate | InputValue, Field(discriminator="kind")]
    failure_criterion: FailureCriterion
    # How far a metric may differ when the experiment is repeated.
    tolerance: Annotated[float, Field(ge=0)]
    seed: int


class AuthorKind(StrEnum):
    PERSON = "person"
    AGENT = "agent"


class Author(_Declared):
    name: Text
    kind: AuthorKind


@dataclass(frozen=True, slots=True)
class Case:
    id: str
    # The day of the forecast. Nothing learned later may be among the inputs.
    cutoff: date
    inputs: Mapping[str, str]
    # When each input was known.
    known_on: Mapping[str, date]
    outcome: bool
    outcome_known_on: date

    @property
    def week(self) -> tuple[int, int]:
        year, week, _ = self.cutoff.isocalendar()
        return year, week


@dataclass(frozen=True, slots=True)
class Hashes:
    """Of exactly what the candidate gets, and of what is kept from it."""

    train: str
    test: str
    outcomes: str


@dataclass(frozen=True, slots=True)
class Challenge:
    """Training cases with outcomes, and test cases whose outcomes stay with the evaluator."""

    name: str
    train: tuple[Case, ...]
    test: tuple[Case, ...]

    def __post_init__(self) -> None:
        if not self.train or len({case.week for case in self.test}) < MIN_TEST_WEEKS:
            raise ChallengeError(f"needs training cases, and test cases from {MIN_TEST_WEEKS} weeks or more")
        names = self.inputs
        if {ROW, OUTCOME} & set(names):
            raise ChallengeError(f"{ROW} and {OUTCOME} cannot be names of inputs")
        cases = (*self.train, *self.test)
        if len({case.id for case in cases}) < len(cases):
            raise ChallengeError("a case is there twice")
        if any(set(case.inputs) != set(names) or set(case.known_on) != set(names) for case in cases):
            raise ChallengeError("every case needs the same inputs, each with the day when it was known")

    @property
    def inputs(self) -> tuple[str, ...]:
        return tuple(sorted(self.test[0].inputs))

    def refuse_leakage(self) -> None:
        """Inputs must be known at their forecast, and training outcomes before the first test forecast."""
        late = {
            name
            for case in (*self.train, *self.test)
            for name in self.inputs
            if case.known_on[name] > case.cutoff
        }
        if late:
            raise LeakageError(f"known only after the forecast: {', '.join(sorted(late))}")
        first = min(case.cutoff for case in self.test)
        if any(case.outcome_known_on > first for case in self.train):
            raise LeakageError("outcomes of training cases became known only after the first test forecast")

    def files(self, seed: int) -> tuple[dict[str, bytes], tuple[Case, ...]]:
        """What the candidate gets, and the test cases in the order of their row numbers.

        Rows are shuffled and numbered, because an identifier or a position could give an outcome away.
        """
        random = Random(seed)  # noqa: S311 - repeatable on purpose
        train, test = list(self.train), list(self.test)
        random.shuffle(train)
        random.shuffle(test)
        columns = [ROW, *self.inputs]
        return {
            "train.csv": _table(
                [*columns, OUTCOME],
                ({ROW: row, **case.inputs, OUTCOME: int(case.outcome)} for row, case in enumerate(train)),
            ),
            "test.csv": _table(columns, ({ROW: row, **case.inputs} for row, case in enumerate(test))),
        }, tuple(test)

    def hashes(self, seed: int) -> Hashes:
        files, _ = self.files(seed)
        outcomes = sorted((case.id, int(case.outcome)) for case in self.test)
        return Hashes(
            train=_sha256(files["train.csv"]),
            test=_sha256(files["test.csv"]),
            # Without the seed, so that every experiment on the same outcomes is found.
            outcomes=_sha256(repr(outcomes).encode()),
        )


def _table(columns: Sequence[str], rows: Iterable[Mapping[str, object]]) -> bytes:
    text = io.StringIO()
    writer = csv.DictWriter(text, columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return text.getvalue().encode()


def _sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()
