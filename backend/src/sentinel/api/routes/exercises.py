"""Tabletop exercises: abstract intrusions to play through as a team."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel, ConfigDict

from sentinel.api.caching import shared_cache
from sentinel.api.errors import Problem
from sentinel.scenarios import tabletop
from sentinel.scenarios.domain import End
from sentinel.scenarios.exercises import EXERCISES
from sentinel.scenarios.tabletop import EventKind, Exercise

router = APIRouter(prefix="/exercises", tags=["exercises"], dependencies=[Depends(shared_cache())])


class _View(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ExerciseSummary(_View):
    id: str
    title: str
    situation: str
    goal: str


class ExerciseOutcome(_View):
    # Of all runs, the share in which the team ended the intrusion before the goal was reached.
    stopped: float
    # The share of all runs in which it was noticed at each stage, whether or not in time.
    noticed: dict[str, float]
    # From the start to the end, over the runs in which it was stopped. Null if there are none.
    median_days: float | None


class ExerciseShift(_View):
    """The outcome if everything that rests on one assumption is at one end of its range."""

    assumption: str
    end: End
    outcome: ExerciseOutcome


class ExerciseEvent(_View):
    day: int
    kind: EventKind
    stage: str


class ExerciseRun(_View):
    # A simulation under assumptions. It says nothing about what will happen.
    kind: Literal["scenario"] = "scenario"
    exercise: Exercise
    model_assumptions: list[str]
    seed: int
    runs: int
    outcome: ExerciseOutcome
    shifts: list[ExerciseShift]
    # One of the runs, day by day, to play through.
    timeline: list[ExerciseEvent]


@router.get("")
def list_exercises() -> list[ExerciseSummary]:
    """List the tabletop exercises."""
    return [ExerciseSummary.model_validate(exercise) for exercise in EXERCISES.values()]


@router.get("/{exercise_id}", responses={404: {"model": Problem}})
def run_exercise(
    exercise_id: Annotated[str, Path(max_length=40)],
    seed: Annotated[int, Query(ge=0, le=2**31 - 1, description="The same seed gives the same run")] = 1,
) -> ExerciseRun:
    """Simulate an exercise many times, and give one run to play through."""
    exercise = EXERCISES.get(exercise_id)
    if exercise is None:
        raise HTTPException(404, "There is no such exercise.")
    found = tabletop.simulate(exercise, seed)
    return ExerciseRun(
        exercise=exercise,
        model_assumptions=list(tabletop.MODEL_ASSUMPTIONS),
        seed=found.seed,
        runs=found.runs,
        outcome=ExerciseOutcome.model_validate(found.outcome),
        shifts=[ExerciseShift.model_validate(shift) for shift in found.shifts],
        timeline=[ExerciseEvent.model_validate(event) for event in found.timeline],
    )
