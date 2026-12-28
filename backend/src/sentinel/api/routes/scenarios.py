"""Scenarios: which defensive measures to choose, under stated assumptions."""

import uuid
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from sentinel.accounts import service as accounts
from sentinel.accounts.domain import Member, Outcome
from sentinel.api.access import AnalystDep, ViewerDep, WriterDep, action_name
from sentinel.api.caching import shared_cache
from sentinel.api.dependencies import SessionDep
from sentinel.api.errors import Problem
from sentinel.scenarios import planner, store
from sentinel.scenarios.domain import Assumption, End, Scenario, Statement
from sentinel.scenarios.example import EXAMPLE
from sentinel.scenarios.planner import LimitKind

router = APIRouter(prefix="/scenarios", tags=["scenarios"])

_GUARDED: dict[int | str, dict[str, Any]] = {401: {"model": Problem}, 403: {"model": Problem}}
_NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"model": Problem}}


class _View(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ScenarioLimit(_View):
    kind: LimitKind
    # The measures or the threat that it is about. Empty for the budget.
    about: list[str]


class DefencePlan(_View):
    measures: list[str]
    cost: float
    # The expected loss that is left.
    loss: float
    loss_by_threat: dict[str, float]


class AssumptionShift(_View):
    """What happens if everything that rests on one assumption is at one end of its range."""

    assumption: str
    end: End
    # The best plan of the scenario, under the changed assumption.
    kept: DefencePlan
    kept_breaks: list[ScenarioLimit]
    # The best plan then. Null if no combination is within the limits.
    best: DefencePlan | None
    # How much more loss the kept plan leaves than the best one. Null if one of them does not hold.
    regret: float | None


class ScenarioResult(_View):
    # A comparison under assumptions. It says nothing about what will happen.
    kind: Literal["scenario"] = "scenario"
    assumptions: list[Assumption]
    model_assumptions: list[str]
    without_measures: DefencePlan
    # Each measure alone, whether or not it is within the limits.
    alone: list[DefencePlan]
    # Null if no combination is within the limits. `conflict` then names limits that clash.
    best: DefencePlan | None
    conflict: list[ScenarioLimit]
    shifts: list[AssumptionShift]


class ScenarioExample(BaseModel):
    scenario: Scenario
    result: ScenarioResult


class ScenarioVersion(_View):
    id: uuid.UUID
    version: int
    # Why this version was made.
    reason: str
    author: str
    at: datetime
    scenario: Scenario


class NewScenario(BaseModel):
    reason: Statement
    scenario: Scenario


class NewScenarioVersion(NewScenario):
    # The version that was changed. Refused if a later one exists.
    based_on: Annotated[int, Field(ge=1, le=1_000_000)]


def _result(scenario: Scenario) -> ScenarioResult:
    found = planner.solve(scenario)
    return ScenarioResult(
        assumptions=list(scenario.assumptions),
        model_assumptions=list(planner.MODEL_ASSUMPTIONS),
        without_measures=DefencePlan.model_validate(found.without_measures),
        alone=[DefencePlan.model_validate(plan) for plan in found.alone],
        best=DefencePlan.model_validate(found.best) if found.best else None,
        conflict=[ScenarioLimit.model_validate(limit) for limit in found.conflict],
        shifts=[AssumptionShift.model_validate(shift) for shift in found.shifts],
    )


@router.get("/example", dependencies=[Depends(shared_cache())])
def get_example() -> ScenarioExample:
    """Show a made-up scenario and its result. It describes no real organisation."""
    return ScenarioExample(scenario=EXAMPLE, result=_result(EXAMPLE))


@router.post("/plan", responses=_GUARDED)
def plan_draft(scenario: Scenario, _: ViewerDep) -> ScenarioResult:
    """Find the best measures for a scenario without saving it."""
    return _result(scenario)


# Not for viewers: anyone with a Google account can become one.
@router.get("", responses=_GUARDED)
def list_scenarios(session: SessionDep, _: AnalystDep) -> list[ScenarioVersion]:
    """List the latest version of each scenario, newest first."""
    return [ScenarioVersion.model_validate(item) for item in store.list_latest(session)]


@router.get("/{scenario_id}/versions", responses=_GUARDED | _NOT_FOUND)
def list_versions(session: SessionDep, scenario_id: uuid.UUID, _: AnalystDep) -> list[ScenarioVersion]:
    """List every version of a scenario, newest first."""
    versions = store.list_versions(session, scenario_id)
    if not versions:
        raise HTTPException(404, "There is no such scenario.")
    return [ScenarioVersion.model_validate(item) for item in versions]


@router.post("", status_code=201, responses=_GUARDED)
def save_scenario(
    new: NewScenario, request: Request, member: AnalystDep, writer: WriterDep
) -> ScenarioVersion:
    """Save a new scenario as version 1."""
    now = datetime.now(UTC)
    scenario_id, version = store.save(writer, new.scenario, reason=new.reason, account_id=member.id, now=now)
    return _saved(request, member, writer, new, (scenario_id, version, now))


@router.post(
    "/{scenario_id}/versions", status_code=201, responses=_GUARDED | _NOT_FOUND | {409: {"model": Problem}}
)
def save_version(
    scenario_id: uuid.UUID, new: NewScenarioVersion, request: Request, member: AnalystDep, writer: WriterDep
) -> ScenarioVersion:
    """Save a changed scenario as its next version. Earlier versions stay as they are."""
    based_on = store.find(writer, scenario_id, new.based_on)
    if based_on is None:
        raise HTTPException(404, "There is no such version of a scenario.")
    now = datetime.now(UTC)
    try:
        version = store.save_next(
            writer, based_on, new.scenario, reason=new.reason, account_id=member.id, now=now
        )
    except store.ConflictError as error:
        raise HTTPException(409, str(error)) from error
    return _saved(request, member, writer, new, (scenario_id, version, now))


def _saved(
    request: Request,
    member: Member,
    writer: WriterDep,
    new: NewScenario,
    key: tuple[uuid.UUID, int, datetime],
) -> ScenarioVersion:
    scenario_id, version, now = key
    accounts.record(
        writer,
        member,
        action_name(request),
        Outcome.DONE,
        # Without the title, which could say more than the log should.
        target=f"scenario {scenario_id} version {version}",
        request_id=request.state.request_id,
        now=now,
    )
    return ScenarioVersion(
        id=scenario_id,
        version=version,
        reason=new.reason,
        author=member.name,
        at=now,
        scenario=new.scenario,
    )
