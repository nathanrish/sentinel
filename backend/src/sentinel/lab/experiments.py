"""The record of every experiment, whatever came out. Nothing in it is ever changed (ADR-040)."""

import hashlib
import uuid
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, UniqueConstraint, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, Session, mapped_column

from sentinel.lab.domain import Author, Challenge, Hashes, Protocol
from sentinel.lab.evaluation import LIMITS, Evaluation, Runner, Verdict, baseline_forecasts, evaluate
from sentinel.lab.sandbox import Limits, Run
from sentinel.platform.db import Base, SessionFactory

MAX_PROGRAM_CHARACTERS = 200_000
MAX_TITLE_CHARACTERS = 80
_KEPT_ERRORS = 10_000


class ExperimentError(Exception):
    """The experiment cannot be submitted or repeated. The message is safe to show."""


class ExperimentRow(Base):
    __tablename__ = "experiments"
    __table_args__ = (
        CheckConstraint("attempt >= 1", name="attempt"),
        CheckConstraint("program ~ '\\S'", name="program"),
        CheckConstraint("title ~ '\\S'", name="title"),
        UniqueConstraint("outcomes_sha256", "attempt"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    # What the author calls the candidate.
    title: Mapped[str]
    author: Mapped[dict[str, Any]] = mapped_column(JSONB)
    protocol: Mapped[dict[str, Any]] = mapped_column(JSONB)
    program: Mapped[str]
    challenge: Mapped[str]
    train_sha256: Mapped[str]
    test_sha256: Mapped[str]
    outcomes_sha256: Mapped[str]
    # Which experiment on the same outcomes this is.
    attempt: Mapped[int]
    # Whether the author may have read about some of the outcomes before.
    foreknowledge: Mapped[bool]
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ExperimentRunRow(Base):
    __tablename__ = "experiment_runs"
    __table_args__ = (CheckConstraint("number >= 1", name="number"),)

    experiment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("experiments.id"), primary_key=True)
    # 1 is the result. Later ones repeat it.
    number: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    verdict: Mapped[str]
    reason: Mapped[str]
    metrics: Mapped[dict[str, float]] = mapped_column(JSONB)
    # How the program ended after each refit, in which image and within which limits. Empty if it never ran.
    rounds: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    # Whether a repetition agrees with the first run within the tolerance. None for the first.
    reproduced: Mapped[bool | None]
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


@dataclass(frozen=True, slots=True)
class Recorded:
    number: int
    verdict: Verdict
    reason: str
    metrics: dict[str, float]
    rounds: list[dict[str, Any]]
    reproduced: bool | None
    at: datetime


@dataclass(frozen=True, slots=True)
class Experiment:
    id: uuid.UUID
    title: str
    author: Author
    protocol: Protocol
    program: str
    challenge: str
    hashes: Hashes
    attempt: int
    # Whether the author may have read about some of the outcomes before.
    foreknowledge: bool
    at: datetime
    runs: tuple[Recorded, ...]

    @property
    def comparison_key(self) -> str:
        """The same for experiments whose scores can be compared: one metric, on the same outcomes."""
        return hashlib.sha256(f"{self.protocol.metric} {self.hashes.outcomes}".encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class Candidate:
    # A few words that tell it from other candidates.
    title: str
    author: Author
    protocol: Protocol
    program: str


class Laboratory:
    """Submits and repeats experiments. A record exists before the program runs, so that none can vanish."""

    def __init__(self, sessions: SessionFactory, runner: Runner) -> None:
        self._sessions = sessions
        self._runner = runner

    @property
    def limits(self) -> Limits:
        return LIMITS

    def submit(self, candidate: Candidate, challenge: Challenge, now: datetime) -> Experiment:
        if not candidate.program.strip() or len(candidate.program) > MAX_PROGRAM_CHARACTERS:
            raise ExperimentError(f"A program needs 1 to {MAX_PROGRAM_CHARACTERS} characters.")
        if not 0 < len(candidate.title.strip()) <= MAX_TITLE_CHARACTERS:
            raise ExperimentError(f"A title needs 1 to {MAX_TITLE_CHARACTERS} characters.")
        # Before anything is recorded, because it says nothing about the candidate.
        for given in challenge.rounds():
            baseline_forecasts(given, candidate.protocol, given.test)
        hashes = challenge.hashes(candidate.protocol.seed)
        known = candidate.author.knows_until
        experiment_id = uuid.uuid4()
        with self._sessions.begin() as session:
            earlier = select(func.count(ExperimentRow.id)).where(
                ExperimentRow.outcomes_sha256 == hashes.outcomes
            )
            attempt = session.scalars(earlier).one() + 1
            session.add(
                ExperimentRow(
                    id=experiment_id,
                    title=candidate.title.strip(),
                    author=candidate.author.model_dump(mode="json"),
                    protocol=candidate.protocol.model_dump(mode="json"),
                    program=candidate.program,
                    challenge=challenge.name,
                    train_sha256=hashes.train,
                    test_sha256=hashes.test,
                    outcomes_sha256=hashes.outcomes,
                    attempt=attempt,
                    foreknowledge=known is not None and known >= challenge.refits[0],
                    at=now,
                )
            )
        found = evaluate(self._runner, candidate.program, challenge, candidate.protocol, attempt)
        return self._record(experiment_id, 1, found, reproduced=None, now=now)

    def repeat(self, experiment_id: uuid.UUID, challenge: Challenge, now: datetime) -> Experiment:
        """Run the same program on the same data again, and compare with the first run."""
        with self._sessions() as session:
            experiment = find(session, experiment_id)
        if experiment is None or not experiment.runs:
            raise ExperimentError("There is no such experiment with a result.")
        if challenge.hashes(experiment.protocol.seed) != experiment.hashes:
            raise ExperimentError("These are not the data of the experiment.")
        found = evaluate(self._runner, experiment.program, challenge, experiment.protocol, experiment.attempt)
        first = experiment.runs[0]
        reproduced = found.verdict is first.verdict and all(
            abs(value - found.metrics[name]) <= experiment.protocol.tolerance
            for name, value in first.metrics.items()
        )
        return self._record(experiment_id, len(experiment.runs) + 1, found, reproduced=reproduced, now=now)

    def _record(
        self,
        experiment_id: uuid.UUID,
        number: int,
        found: Evaluation,
        *,
        reproduced: bool | None,
        now: datetime,
    ) -> Experiment:
        with self._sessions.begin() as session:
            session.add(
                ExperimentRunRow(
                    experiment_id=experiment_id,
                    number=number,
                    verdict=found.verdict.value,
                    reason=found.reason,
                    metrics=dict(found.metrics),
                    rounds=[_kept(run) for run in found.runs],
                    reproduced=reproduced,
                    at=now,
                )
            )
            session.flush()
            experiment = find(session, experiment_id)
        if experiment is None:
            raise LookupError(experiment_id)
        return experiment


def list_all(session: Session, limit: int | None = None) -> Sequence[Experiment]:
    """The newest experiments, or every one, also those that were rejected or never finished."""
    newest = select(ExperimentRow).order_by(ExperimentRow.at.desc(), ExperimentRow.id).limit(limit)
    rows = session.scalars(newest).all()
    runs = _runs(session, [row.id for row in rows])
    return [_experiment(row, runs[row.id]) for row in rows]


def find(session: Session, experiment_id: uuid.UUID) -> Experiment | None:
    row = session.get(ExperimentRow, experiment_id)
    return _experiment(row, _runs(session, [row.id])[row.id]) if row else None


def _kept(run: Run) -> dict[str, Any]:
    """The output itself is too large. Its hash shows whether a repetition said exactly the same."""
    kept = asdict(run)
    output = kept.pop("output")
    return kept | {
        "output_sha256": hashlib.sha256(output.encode()).hexdigest(),
        "errors": run.errors[-_KEPT_ERRORS:],
    }


def _runs(
    session: Session, experiment_ids: Sequence[uuid.UUID]
) -> Mapping[uuid.UUID, list[ExperimentRunRow]]:
    found = defaultdict(list)
    for run in session.scalars(
        select(ExperimentRunRow)
        .where(ExperimentRunRow.experiment_id.in_(experiment_ids))
        .order_by(ExperimentRunRow.number)
    ):
        found[run.experiment_id].append(run)
    return found


def _experiment(row: ExperimentRow, runs: Sequence[ExperimentRunRow]) -> Experiment:
    return Experiment(
        id=row.id,
        title=row.title,
        author=Author.model_validate(row.author),
        protocol=Protocol.model_validate(row.protocol),
        program=row.program,
        challenge=row.challenge,
        hashes=Hashes(row.train_sha256, row.test_sha256, row.outcomes_sha256),
        attempt=row.attempt,
        foreknowledge=row.foreknowledge,
        at=row.at,
        runs=tuple(
            Recorded(
                number=run.number,
                verdict=Verdict(run.verdict),
                reason=run.reason,
                metrics=run.metrics,
                rounds=run.rounds,
                reproduced=run.reproduced,
                at=run.at,
            )
            for run in runs
        ),
    )
