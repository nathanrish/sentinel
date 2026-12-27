"""The effect of one variable on another, only where a stated causal graph identifies it (ADR-035)."""

import math
from collections.abc import Collection, Iterable, Mapping, Sequence, Set
from dataclasses import dataclass
from itertools import combinations

import numpy as np
from numpy.typing import NDArray
from scipy import stats

type Values = NDArray[np.float64]

_CONFIDENCE = 0.95
# Fewer rows than this for each estimated number make the interval unreliable.
_LEAST_ROWS_PER_COLUMN = 10
# A treatment whose variance is explained up to this share by the other variables cannot be told from them.
_MOST_EXPLAINED = 0.999

# What an estimate assumes beyond the graph. The data cannot show whether it holds.
ASSUMPTIONS = (
    "The graph is right: every arrow that is missing from it is missing in reality too.",
    "The rows are independent of each other, and one row's treatment does not change another's outcome.",
    "The outcome changes in a straight line with the treatment and with the variables adjusted for.",
    "The variables are measured without error.",
)


class NotIdentifiedError(Exception):
    """The effect cannot be estimated from the graph or the data. The message says why."""


class CausalGraph:
    """Arrows from causes to effects, and the variables that nobody measured."""

    def __init__(self, arrows: Iterable[tuple[str, str]], hidden: Collection[str] = ()) -> None:
        self._parents: dict[str, set[str]] = {}
        for cause, effect in arrows:
            self._parents.setdefault(cause, set())
            self._parents.setdefault(effect, set()).add(cause)
        self.hidden = frozenset(hidden)
        if unknown := self.hidden - self._parents.keys():
            raise ValueError(f"not in the graph: {', '.join(sorted(unknown))}")
        for name, causes in self._parents.items():
            if name in _ancestors(self._parents, causes):
                raise ValueError(f"{name} would cause itself")

    def adjustment_set(self, treatment: str, outcome: str) -> tuple[str, ...]:
        """Measured variables that close every path but the causal one, none of which can be left out."""
        self._require_measured(treatment, outcome)
        if treatment not in _ancestors(self._parents, {outcome}):
            raise NotIdentifiedError(f"In this graph {treatment} has no effect on {outcome}.")
        # If any set of measured causes works, this one does.
        chosen = {
            name
            for name in _ancestors(self._parents, {treatment, outcome}) - self.hidden - {treatment, outcome}
            if treatment not in _ancestors(self._parents, {name})
        }
        if path := self._open_path(treatment, outcome, chosen):
            between = sorted(self.hidden.intersection(path))
            raise NotIdentifiedError(
                f"{treatment} and {outcome} are also linked through {', '.join(between)}, which nobody "
                "measured. No choice of measured variables separates that link from the effect."
            )
        for name in sorted(chosen):
            if not self._open_path(treatment, outcome, chosen - {name}):
                chosen.remove(name)
        return tuple(sorted(chosen))

    def _require_measured(self, *names: str) -> None:
        for name in names:
            if name not in self._parents:
                raise ValueError(f"not in the graph: {name}")
            if name in self.hidden:
                raise NotIdentifiedError(f"Nobody measured {name}.")

    def _open_path(self, treatment: str, outcome: str, closed: Set[str]) -> list[str] | None:
        """What links the two without following an arrow out of the treatment, by d-separation.

        Two variables are separated if no path joins them in the graph of their ancestors, once the parents of
        each variable are joined, directions are dropped and the closed variables are taken out.
        """
        parents = {name: causes - {treatment} for name, causes in self._parents.items()}
        links: dict[str, set[str]] = {}
        for name in _ancestors(parents, {treatment, outcome, *closed}):
            for one, other in combinations(sorted({name, *parents[name]}), 2):
                links.setdefault(one, set()).add(other)
                links.setdefault(other, set()).add(one)
        paths = [[treatment]]
        seen = {treatment, *closed}
        for path in paths:
            for name in sorted(links.get(path[-1], set()) - seen):
                if name == outcome:
                    return [*path, name]
                seen.add(name)
                paths.append([*path, name])
        return None


def _ancestors(parents: Mapping[str, Set[str]], names: Iterable[str]) -> set[str]:
    """These variables and everything that causes them."""
    found: set[str] = set()
    waiting = list(names)
    while waiting:
        name = waiting.pop()
        if name not in found:
            found.add(name)
            waiting += parents[name]
    return found


@dataclass(frozen=True, slots=True)
class Strength:
    """The share of the remaining variance of treatment and outcome that a variable explains."""

    treatment: float
    outcome: float


@dataclass(frozen=True, slots=True)
class Sensitivity:
    """How strong a hidden common cause would have to be, after Cinelli and Hazlett (2020)."""

    # A cause that explains this share of what is left of treatment and of outcome could be the whole effect.
    explains_estimate: float
    # The same for an interval that would then include zero.
    explains_interval: float
    # What the measured variables explain, for comparison.
    measured: Mapping[str, Strength]


@dataclass(frozen=True, slots=True)
class Estimate:
    treatment: str
    outcome: str
    adjusted_for: tuple[str, ...]
    # The change of the outcome when the treatment goes up by one.
    effect: float
    low: float
    high: float
    rows: int
    assumptions: tuple[str, ...]
    sensitivity: Sensitivity


def estimate(
    graph: CausalGraph, data: Mapping[str, Sequence[float]], treatment: str, outcome: str
) -> Estimate:
    """Least squares on the treatment and the variables that the graph says to adjust for."""
    adjusted_for = graph.adjustment_set(treatment, outcome)
    columns = _columns(data, (treatment, outcome, *adjusted_for))
    target, others = columns[outcome], [columns[name] for name in adjusted_for]
    rows, free = len(target), len(target) - len(others) - 2
    if rows < _LEAST_ROWS_PER_COLUMN * (len(others) + 2):
        raise NotIdentifiedError(f"{rows} rows are too few to adjust for {len(others)} variables.")

    varying = _residuals(columns[treatment], others)
    spread = float(varying @ varying)
    constant = np.ptp(columns[treatment]) == 0
    if constant or spread <= (1 - _MOST_EXPLAINED) * _variation(columns[treatment]):
        fixed = f" once {', '.join(adjusted_for)} is held fixed" if adjusted_for else ""
        raise NotIdentifiedError(f"In this data {treatment} hardly varies{fixed}.")
    effect = float(varying @ target) / spread
    left = _residuals(target, [columns[treatment], *others])
    # An error of its own for each row, so that uneven noise does not narrow the interval.
    error = math.sqrt(float((varying * left) @ (varying * left)) * rows / free) / spread
    margin = float(stats.t.ppf((1 + _CONFIDENCE) / 2, free)) * error
    return Estimate(
        treatment=treatment,
        outcome=outcome,
        adjusted_for=adjusted_for,
        effect=effect,
        low=effect - margin,
        high=effect + margin,
        rows=rows,
        assumptions=ASSUMPTIONS,
        sensitivity=_sensitivity(columns, treatment, outcome, adjusted_for),
    )


def _columns(data: Mapping[str, Sequence[float]], names: Sequence[str]) -> dict[str, Values]:
    if missing := [name for name in names if name not in data]:
        raise NotIdentifiedError(f"The data lacks {', '.join(missing)}, which the graph needs.")
    columns = {name: np.asarray(data[name], dtype=np.float64) for name in names}
    if len({len(column) for column in columns.values()}) > 1:
        raise ValueError("the columns differ in length")
    if not all(np.isfinite(column).all() for column in columns.values()):
        raise ValueError("a value is missing or infinite")
    return columns


def _variation(values: Values) -> float:
    centred = values - values.mean()
    return float(centred @ centred)


def _residuals(values: Values, others: Sequence[Values]) -> Values:
    """What the other columns and a constant leave unexplained."""
    design = np.column_stack([np.ones(len(values)), *others])
    solution = np.linalg.lstsq(design, values)[0]
    residuals: Values = values - design @ solution
    return residuals


def _explained(values: Values, by: Values, others: Sequence[Values]) -> float:
    """The share of what the others leave unexplained that this column explains."""
    before = _variation(_residuals(values, others))
    return 1 - _variation(_residuals(values, [*others, by])) / before if before else 0.0


def _sensitivity(
    columns: Mapping[str, Values], treatment: str, outcome: str, adjusted_for: Sequence[str]
) -> Sensitivity:
    others = {name: columns[name] for name in adjusted_for}
    share = _explained(columns[outcome], columns[treatment], list(others.values()))
    free = len(columns[outcome]) - len(others) - 2
    strength = math.sqrt(share / (1 - share)) if share < 1 else math.inf
    critical = float(stats.t.ppf((1 + _CONFIDENCE) / 2, free - 1)) / math.sqrt(free - 1)
    measured = {}
    for name, column in others.items():
        rest = [other for key, other in others.items() if key != name]
        measured[name] = Strength(
            treatment=_explained(columns[treatment], column, rest),
            outcome=_explained(columns[outcome], column, [columns[treatment], *rest]),
        )
    return Sensitivity(
        explains_estimate=_robustness(strength),
        explains_interval=_robustness(max(0.0, strength - critical)),
        measured=measured,
    )


def _robustness(strength: float) -> float:
    """The robustness value of a partial f. Equation 18 of Cinelli and Hazlett (2020)."""
    if math.isinf(strength):
        return 1.0
    squared = strength**2
    return (math.sqrt(squared**2 + 4 * squared) - squared) / 2
