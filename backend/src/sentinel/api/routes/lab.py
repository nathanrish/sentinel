"""The experiments of the research lab, for reading. They are submitted on the command line (ADR-040)."""

import uuid
from datetime import date, datetime
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict

from sentinel.api.access import AnalystDep
from sentinel.api.dependencies import SessionDep
from sentinel.api.errors import Problem
from sentinel.lab import domain, experiments
from sentinel.lab.domain import AuthorKind
from sentinel.lab.evaluation import Verdict

router = APIRouter(prefix="/lab", tags=["lab"])

_GUARDED: dict[int | str, dict[str, Any]] = {401: {"model": Problem}, 403: {"model": Problem}}


class _View(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ExperimentAuthor(_View):
    name: str
    kind: AuthorKind
    knows_until: date | None


class ExperimentRun(_View):
    # 1 is the result. Later ones repeat it.
    number: int
    verdict: Verdict
    reason: str
    metrics: dict[str, float]
    # Whether a repetition agrees with the first run. Null for the first.
    reproduced: bool | None
    at: datetime


class ExperimentSummary(_View):
    id: uuid.UUID
    title: str
    author: ExperimentAuthor
    question: str
    metric: str
    challenge: str
    # Scores can be compared only between experiments with the same key.
    comparison_key: str
    # Which experiment on the same outcomes this is. Each one makes a win by chance likelier.
    attempt: int
    # Whether the author may have read about some of the outcomes before. Then a win proves little.
    foreknowledge: bool
    at: datetime
    # Empty while it runs, or if it was interrupted.
    runs: list[ExperimentRun]


class ExperimentDetail(ExperimentSummary):
    protocol: domain.Protocol
    program: str


def _summary(experiment: experiments.Experiment) -> dict[str, Any]:
    return {
        "id": experiment.id,
        "title": experiment.title,
        "author": experiment.author,
        "question": experiment.protocol.question,
        "metric": experiment.protocol.metric,
        "challenge": experiment.challenge,
        "comparison_key": experiment.comparison_key,
        "attempt": experiment.attempt,
        "foreknowledge": experiment.foreknowledge,
        "at": experiment.at,
        "runs": experiment.runs,
    }


@router.get("/experiments", responses=_GUARDED)
def list_experiments(
    session: SessionDep, _: AnalystDep, limit: Annotated[int, Query(ge=1, le=200)] = 100
) -> list[ExperimentSummary]:
    """The newest experiments first, with the rejected and unfinished ones."""
    return [ExperimentSummary(**_summary(item)) for item in experiments.list_all(session, limit)]


@router.get("/experiments/{experiment_id}", responses={**_GUARDED, 404: {"model": Problem}})
def get_experiment(session: SessionDep, experiment_id: uuid.UUID, _: AnalystDep) -> ExperimentDetail:
    found = experiments.find(session, experiment_id)
    if found is None:
        raise HTTPException(404, "There is no such experiment.")
    return ExperimentDetail(**_summary(found), protocol=found.protocol, program=found.program)
