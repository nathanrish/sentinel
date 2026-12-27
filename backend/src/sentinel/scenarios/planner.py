"""The best measures within the limits, by trying every combination."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum

from sentinel.scenarios.domain import Scenario

# What every result assumes, whatever the scenario says.
MODEL_ASSUMPTIONS = (
    "Measures against the same threat work independently: two that each halve its loss leave a quarter.",
    "Threats are independent, so their expected losses add up.",
    "A measure has no effect other than those stated, and does not create a new threat.",
    "Costs are known exactly. Only losses and effects have ranges.",
)
# Sums and products of decimals miss by about this share.
_ROUNDING = 1e-9


class End(StrEnum):
    LOW = "low"
    LIKELY = "likely"
    HIGH = "high"


class LimitKind(StrEnum):
    BUDGET = "budget"
    REQUIRED = "required"
    EXCLUSIVE = "exclusive"
    LEAST_REDUCTION = "least_reduction"


@dataclass(frozen=True, slots=True)
class Limit:
    kind: LimitKind
    # The measures or the threat that it is about. Empty for the budget.
    about: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Plan:
    measures: tuple[str, ...]
    cost: float
    # The expected loss that is left.
    loss: float
    loss_by_threat: Mapping[str, float]


@dataclass(frozen=True, slots=True)
class Shift:
    """What happens if everything that rests on one assumption is at one end of its range."""

    assumption: str
    end: End
    # The first plan, under the changed assumption.
    kept: Plan
    kept_breaks: tuple[Limit, ...]
    # The best plan then. None if no combination is within the limits.
    best: Plan | None
    # How much more loss the first plan leaves than the best one. None if one of them does not hold.
    regret: float | None


@dataclass(frozen=True, slots=True)
class Result:
    without_measures: Plan
    # Each measure alone, whether or not it is within the limits.
    alone: tuple[Plan, ...]
    # None if no combination is within the limits. `conflict` then says which limits clash.
    best: Plan | None
    conflict: tuple[Limit, ...]
    shifts: tuple[Shift, ...]


class _Table:
    """The outcome of every combination. Bit i of a combination's number stands for measure i."""

    def __init__(self, scenario: Scenario, ends: Mapping[str, End]) -> None:
        self._scenario = scenario
        self._names = [measure.id for measure in scenario.measures]
        self._numbers = range(1 << len(self._names))
        self.costs = _accumulate([measure.cost for measure in scenario.measures], 0.0, lambda a, b: a + b)
        self._left = {threat.id: self._losses_left(threat.id, ends) for threat in scenario.threats}
        self.losses = [sum(row) for row in zip(*self._left.values(), strict=True)]

    def _losses_left(self, threat_id: str, ends: Mapping[str, End]) -> list[float]:
        threat = next(item for item in self._scenario.threats if item.id == threat_id)
        kept = dict.fromkeys(self._names, 1.0)
        for effect in self._scenario.effects:
            if effect.threat == threat_id:
                kept[effect.measure] = 1 - getattr(effect.reduction, ends.get(effect.assumption, End.LIKELY))
        loss: float = getattr(threat.loss, ends.get(threat.assumption, End.LIKELY))
        return _accumulate(list(kept.values()), loss, lambda a, b: a * b)

    def plan(self, number: int) -> Plan:
        return Plan(
            measures=tuple(name for bit, name in enumerate(self._names) if number >> bit & 1),
            cost=self.costs[number],
            loss=self.losses[number],
            loss_by_threat={threat: left[number] for threat, left in self._left.items()},
        )

    def number_of(self, measures: Sequence[str]) -> int:
        return sum(1 << self._names.index(name) for name in measures)

    def within(self, limit: Limit) -> Callable[[int], bool]:
        if limit.kind is LimitKind.BUDGET:
            budget = self._scenario.limits.budget or 0.0
            return lambda number: self.costs[number] <= budget * (1 + _ROUNDING)
        if limit.kind is LimitKind.LEAST_REDUCTION:
            [threat] = [item for item in self._scenario.threats if item.id == limit.about[0]]
            left = self._left[threat.id]
            most = left[0] * (1 - (threat.least_reduction or 0.0) + _ROUNDING)
            return lambda number: left[number] <= most
        measures = self.number_of(limit.about)
        if limit.kind is LimitKind.REQUIRED:
            return lambda number: number & measures == measures
        return lambda number: (number & measures).bit_count() <= 1

    def best(self, limits: Sequence[Limit]) -> int | None:
        """The least loss. Among equal ones the cheapest, then the one with the fewest measures."""
        allowed = list(self._numbers)
        for rule in map(self.within, limits):
            allowed = [number for number in allowed if rule(number)]
        if not allowed:
            return None
        most = min(self.losses[number] for number in allowed) * (1 + _ROUNDING)
        equal = (number for number in allowed if self.losses[number] <= most)
        return min(equal, key=lambda number: (self.costs[number], number.bit_count(), number))


def _accumulate(
    values: Sequence[float], start: float, combine: Callable[[float, float], float]
) -> list[float]:
    """Entry n combines the start with the values whose bits are set in n."""
    entries = [start]
    for value in values:
        entries += [combine(entry, value) for entry in entries]
    return entries


def _limits(scenario: Scenario) -> list[Limit]:
    limits = [Limit(LimitKind.BUDGET)] if scenario.limits.budget is not None else []
    limits += [Limit(LimitKind.REQUIRED, (name,)) for name in dict.fromkeys(scenario.limits.required)]
    limits += [Limit(LimitKind.EXCLUSIVE, group) for group in scenario.limits.exclusive]
    limits += [
        Limit(LimitKind.LEAST_REDUCTION, (threat.id,))
        for threat in scenario.threats
        if threat.least_reduction is not None
    ]
    return limits


def _conflict(table: _Table, limits: Sequence[Limit]) -> tuple[Limit, ...]:
    """Limits that clash, from which none can be left out: each one that is not needed is dropped."""
    needed = list(limits)
    for limit in limits:
        others = [item for item in needed if item is not limit]
        if table.best(others) is None:
            needed = others
    return tuple(needed)


def _shift(scenario: Scenario, limits: Sequence[Limit], first: Plan, assumption: str, end: End) -> Shift:
    table = _Table(scenario, {assumption: end})
    number = table.number_of(first.measures)
    breaks = tuple(limit for limit in limits if not table.within(limit)(number))
    best = table.best(limits)
    regret = None
    if best is not None and not breaks:
        regret = max(0.0, table.losses[number] - table.losses[best])
    return Shift(
        assumption=assumption,
        end=end,
        kept=table.plan(number),
        kept_breaks=breaks,
        best=None if best is None else table.plan(best),
        regret=regret,
    )


def solve(scenario: Scenario) -> Result:
    table = _Table(scenario, {})
    limits = _limits(scenario)
    number = table.best(limits)
    best = None if number is None else table.plan(number)
    return Result(
        without_measures=table.plan(0),
        alone=tuple(table.plan(table.number_of([measure.id])) for measure in scenario.measures),
        best=best,
        conflict=_conflict(table, limits) if best is None else (),
        shifts=tuple(
            _shift(scenario, limits, best, assumption.id, end)
            for assumption in scenario.assumptions
            for end in (End.LOW, End.HIGH)
        )
        if best
        else (),
    )
