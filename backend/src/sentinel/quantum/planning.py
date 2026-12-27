"""What to move first: how long data must stay secret, against how long the move takes (ADR-038).

This is a planning rule, often called Mosca's inequality. It does not predict quantum computers.
"""

from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from graphlib import TopologicalSorter
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from sentinel.quantum.domain import Exposure, Purpose
from sentinel.quantum.inventory import Inventory, System

# What every plan assumes, whatever is entered.
MODEL_ASSUMPTIONS = (
    "Nobody knows when a quantum computer can break today's public-key cryptography, or whether one ever "
    "will. The years entered for it are an assumption, not a prediction.",
    "Recorded traffic can be decrypted later, so its data must no longer need secrecy at that time.",
    "A signature only has to be replaced before that time, because it cannot be forged earlier.",
    "A system can move only after every system that it needs and that has to move too.",
)

Years = Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]
Basis = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class YearRange(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    low: Years
    high: Years

    @model_validator(mode="after")
    def _in_order(self) -> Self:
        if self.low > self.high:
            raise ValueError("a range needs low <= high")
        return self


class Need(BaseModel):
    """What is known about one system. None where nobody knows it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    system: Annotated[str, Field(max_length=1000)]
    secret_for: YearRange | None = None
    move_takes: YearRange | None = None


class PlanningAssumptions(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    # Years from now until a quantum computer could break today's public-key cryptography.
    horizon: YearRange
    # Where that range comes from.
    horizon_basis: Basis
    needs: Annotated[tuple[Need, ...], Field(max_length=5000)] = ()

    @model_validator(mode="after")
    def _once_each(self) -> Self:
        systems = [need.system for need in self.needs]
        if len(set(systems)) < len(systems):
            raise ValueError("a system is there twice")
        return self


class Verdict(StrEnum):
    # Even with every range at its best end.
    TOO_LATE = "too_late"
    # It depends on where in the ranges the truth lies.
    DEPENDS = "depends"
    # Nobody entered how long the data must stay secret, or how long the move takes.
    UNKNOWN = "unknown"
    # Even with every range at its worst end.
    IN_TIME = "in_time"


@dataclass(frozen=True, slots=True)
class Margin:
    """The years left to start the move. Negative if it should have started already."""

    low: float
    high: float


@dataclass(frozen=True, slots=True)
class Step:
    system: str
    purposes: tuple[Purpose, ...]
    # None if something needed for it is unknown.
    margin: Margin | None
    verdict: Verdict
    # Systems of this plan that have to move before it.
    after: tuple[str, ...]
    # Steps with the same number can go on at the same time.
    wave: int


@dataclass(frozen=True, slots=True)
class MigrationPlan:
    # Empty if there is a cycle.
    steps: tuple[Step, ...]
    # Systems that each need the next one, with the first again at the end. They have to move together.
    # Some of them may not have to move and only link the others.
    cycle: tuple[str, ...]
    # Systems with cryptography that is too weak already. To be replaced now, whatever the plan says.
    weak_today: tuple[str, ...]
    # Systems whose cryptography the inventory leaves open, in full or in part. They are not safe.
    to_clarify: tuple[str, ...]
    # Vulnerable, weak or unknown assets that the inventory ties to no system, so that no step covers them.
    unplaced: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _Urgency:
    margin: Margin | None
    verdict: Verdict

    @property
    def rank(self) -> tuple[int, float]:
        return list(Verdict).index(self.verdict), self.margin.low if self.margin else 0.0


def assess(horizon: YearRange, need: Need | None, purposes: Sequence[Purpose]) -> Margin | None:
    """How many years are left before the move has to start: a range, never a date."""
    if need is None or need.move_takes is None:
        return None
    secret_for = need.secret_for
    if tuple(purposes) == (Purpose.SIGNATURE,):
        secret_for = YearRange(low=0, high=0)
    if secret_for is None:
        return None
    return Margin(
        low=horizon.low - secret_for.high - need.move_takes.high,
        high=horizon.high - secret_for.low - need.move_takes.low,
    )


def plan(inventory: Inventory, assumptions: PlanningAssumptions) -> MigrationPlan:
    """Order the systems that have to move: what others need goes first, and then what is most urgent."""
    systems = {system.ref: system for system in inventory.systems}
    needs = {need.system: need for need in assumptions.needs}
    if unknown := sorted(needs.keys() - systems.keys()):
        raise ValueError(f"not in the inventory: {', '.join(unknown)}")
    moving = {ref: system for ref, system in systems.items() if system.exposure is Exposure.VULNERABLE}
    before = {ref: _reachable(systems, ref) & (moving.keys() - {ref}) for ref in moving}
    weak_today, to_clarify = _besides(inventory)
    unplaced = _unplaced(inventory)
    if stuck := next(((a, b) for a in before for b in sorted(before[a]) if a in before[b]), None):
        there, back = _path(systems, *stuck), _path(systems, *reversed(stuck))
        return MigrationPlan((), (*there, *back[1:]), weak_today, to_clarify, unplaced)
    sorter = TopologicalSorter({ref: sorted(others) for ref, others in before.items()})
    sorter.prepare()
    urgency = {
        ref: _urgency(assess(assumptions.horizon, needs.get(ref), system.purposes))
        for ref, system in moving.items()
    }
    # A system is as urgent as the most urgent one that waits for it.
    rank = {
        ref: min(urgency[other].rank for other in moving if other == ref or ref in before[other])
        for ref in moving
    }
    steps: list[Step] = []
    wave = 1
    while sorter.is_active():
        ready = sorted(sorter.get_ready(), key=lambda ref: (rank[ref], ref))
        steps += [_step(moving[ref], urgency[ref], tuple(sorted(before[ref])), wave) for ref in ready]
        sorter.done(*ready)
        wave += 1
    return MigrationPlan(tuple(steps), (), weak_today, to_clarify, unplaced)


def _besides(inventory: Inventory) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Systems that use something weak today, and systems with something unknown."""
    exposures = {asset.ref: asset.exposure for asset in inventory.assets}
    used = {
        system.ref: {exposures[name] for name in inventory.part_of(system.uses)}
        for system in inventory.systems
    }
    return (
        tuple(ref for ref, found in used.items() if Exposure.WEAK_TODAY in found),
        tuple(ref for ref, found in used.items() if not found or Exposure.UNKNOWN in found),
    )


def _unplaced(inventory: Inventory) -> tuple[str, ...]:
    placed = inventory.part_of(name for system in inventory.systems for name in system.uses)
    concerning = (Exposure.VULNERABLE, Exposure.WEAK_TODAY, Exposure.UNKNOWN)
    return tuple(
        asset.ref for asset in inventory.assets if asset.exposure in concerning and asset.ref not in placed
    )


def _step(system: System, urgency: _Urgency, after: tuple[str, ...], wave: int) -> Step:
    return Step(
        system=system.ref,
        purposes=system.purposes,
        margin=urgency.margin,
        verdict=urgency.verdict,
        after=after,
        wave=wave,
    )


def _urgency(margin: Margin | None) -> _Urgency:
    if margin is None:
        return _Urgency(None, Verdict.UNKNOWN)
    if margin.high < 0:
        return _Urgency(margin, Verdict.TOO_LATE)
    return _Urgency(margin, Verdict.IN_TIME if margin.low >= 0 else Verdict.DEPENDS)


def _reachable(systems: Mapping[str, System], start: str) -> set[str]:
    """Everything that a system needs, also through others. Itself too, if it is part of a cycle."""
    found: set[str] = set()
    waiting = list(systems[start].needs)
    while waiting:
        ref = waiting.pop()
        if ref not in found:
            found.add(ref)
            waiting += systems[ref].needs
    return found


def _path(systems: Mapping[str, System], start: str, end: str) -> tuple[str, ...]:
    """The shortest way from a system to one that it needs, with both."""
    came_from: dict[str, str] = {}
    waiting = deque([start])
    while waiting and end not in came_from:
        ref = waiting.popleft()
        for needed in systems[ref].needs:
            if needed not in came_from:
                came_from[needed] = ref
                waiting.append(needed)
    path = [end]
    while path[-1] != start:
        path.append(came_from[path[-1]])
    return tuple(reversed(path))
