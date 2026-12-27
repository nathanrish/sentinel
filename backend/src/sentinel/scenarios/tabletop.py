"""Tabletop exercises: does the team stop an abstract intrusion in time? (ADR-036)

An intrusion is a row of stages that take some days. Nothing here says how any stage is done.
"""

import math
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from random import Random
from statistics import median
from typing import Annotated, Self

from pydantic import Field, model_validator

from sentinel.scenarios.domain import Assumption, End, Id, Name, Part, Range, Statement, check_parts

RUNS = 1000
MAX_STAGES = 8

# What every exercise assumes, whatever its template says.
MODEL_ASSUMPTIONS = (
    "The stages follow each other in the stated order, and the intruder never gives up or goes back.",
    "How long a stage lasts and how soon it is noticed are independent, with the same chance every day.",
    "Once the team has noticed the intrusion, it always finds and ends it after the response time.",
)

Days = Annotated[float, Field(ge=1, le=365, allow_inf_nan=False)]


class DayRange(Range):
    """An average number of days."""

    low: Days
    likely: Days
    high: Days


class Timing(Part):
    days: DayRange
    assumption: Id


class Stage(Part):
    id: Id
    name: Name
    # What the team could see, never how the stage is done.
    signs: Statement
    # For the team to discuss.
    questions: Annotated[tuple[Statement, ...], Field(min_length=1, max_length=5)]
    # Until the intruder reaches the next stage, or the goal after the last one.
    lasts: Timing
    # Until the team would notice it.
    noticed_after: Timing


class Exercise(Part):
    id: Id
    title: Name
    situation: Statement
    # What the team wants to prevent.
    goal: Name
    assumptions: Annotated[tuple[Assumption, ...], Field(min_length=1)]
    stages: Annotated[tuple[Stage, ...], Field(min_length=1, max_length=MAX_STAGES)]
    # From noticing the intrusion to its end.
    response: Timing

    @model_validator(mode="after")
    def _complete(self) -> Self:
        used = {self.response.assumption}
        for stage in self.stages:
            used |= {stage.lasts.assumption, stage.noticed_after.assumption}
        check_parts(assumptions=self.assumptions, used=used, others={"stage": self.stages})
        return self


@dataclass(frozen=True, slots=True)
class Outcome:
    # Of all runs, the share in which the team ended the intrusion before the goal was reached.
    stopped: float
    # The share of all runs in which it was noticed at each stage, whether or not in time.
    noticed: Mapping[str, float]
    # From the start to the end, over the runs in which it was stopped. None if there are none.
    median_days: float | None


@dataclass(frozen=True, slots=True)
class Shift:
    assumption: str
    end: End
    outcome: Outcome


class EventKind(StrEnum):
    ENTERED = "entered"
    NOTICED = "noticed"
    STOPPED = "stopped"
    GOAL_REACHED = "goal_reached"


@dataclass(frozen=True, slots=True)
class Event:
    day: int
    kind: EventKind
    stage: str


@dataclass(frozen=True, slots=True)
class Result:
    seed: int
    runs: int
    outcome: Outcome
    shifts: tuple[Shift, ...]
    # The first run, day by day, to play through.
    timeline: tuple[Event, ...]


@dataclass(frozen=True, slots=True)
class _Luck:
    """One run's random numbers. Every variant uses the same, so that only the assumption differs."""

    lasts: Sequence[float]
    noticed: Sequence[float]
    response: float


def simulate(exercise: Exercise, seed: int) -> Result:
    # Not for security: the same seed must give the same exercise.
    random = Random(seed)  # noqa: S311
    lucks = [
        _Luck(
            lasts=[random.random() for _ in exercise.stages],
            noticed=[random.random() for _ in exercise.stages],
            response=random.random(),
        )
        for _ in range(RUNS)
    ]
    return Result(
        seed=seed,
        runs=RUNS,
        outcome=_outcome(exercise, lucks, {}),
        shifts=tuple(
            Shift(assumption.id, end, _outcome(exercise, lucks, {assumption.id: end}))
            for assumption in exercise.assumptions
            for end in (End.LOW, End.HIGH)
        ),
        timeline=tuple(_play(exercise, lucks[0], {})),
    )


def _outcome(exercise: Exercise, lucks: Sequence[_Luck], ends: Mapping[str, End]) -> Outcome:
    noticed: Counter[str] = Counter()
    stopped: list[int] = []
    for luck in lucks:
        events = _play(exercise, luck, ends)
        noticed.update(event.stage for event in events if event.kind is EventKind.NOTICED)
        if events[-1].kind is EventKind.STOPPED:
            stopped.append(events[-1].day)
    return Outcome(
        stopped=len(stopped) / len(lucks),
        noticed={stage.id: noticed[stage.id] / len(lucks) for stage in exercise.stages},
        median_days=median(stopped) if stopped else None,
    )


def _play(exercise: Exercise, luck: _Luck, ends: Mapping[str, End]) -> list[Event]:
    """One run, until the intrusion is stopped or reaches its goal."""
    events: list[Event] = []
    day = 0
    stopped_on: int | None = None
    for stage, lasts, noticed in zip(exercise.stages, luck.lasts, luck.noticed, strict=True):
        events.append(Event(day, EventKind.ENTERED, stage.id))
        leaves = day + _days(stage.lasts, lasts, ends)
        notices = day + _days(stage.noticed_after, noticed, ends)
        if stopped_on is None and notices <= leaves:
            events.append(Event(notices, EventKind.NOTICED, stage.id))
            stopped_on = notices + _days(exercise.response, luck.response, ends)
        if stopped_on is not None and stopped_on <= leaves:
            return [*events, Event(stopped_on, EventKind.STOPPED, stage.id)]
        day = leaves
    return [*events, Event(day, EventKind.GOAL_REACHED, exercise.stages[-1].id)]


def _days(timing: Timing, luck: float, ends: Mapping[str, End]) -> int:
    """Whole days until something with the same chance every day happens, at least one."""
    average: float = getattr(timing.days, ends.get(timing.assumption, End.LIKELY))
    if average <= 1:
        return 1
    return max(1, math.ceil(math.log(1 - luck) / math.log(1 - 1 / average)))
