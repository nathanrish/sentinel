"""What a scenario is: threats, measures, and the assumed effects of one on the other."""

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence, Set
from enum import StrEnum
from typing import Annotated, Protocol, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

# Each measure doubles the combinations that the planner tries: 12 make 4,096.
MAX_MEASURES = 12
MAX_THREATS = 10
MAX_ASSUMPTIONS = 20

Id = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]{0,39}$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Statement = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
Amount = Annotated[float, Field(ge=0, le=1e15, allow_inf_nan=False)]
Share = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]


class Part(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Range(Part):
    low: float
    likely: float
    high: float

    @model_validator(mode="after")
    def _in_order(self) -> Self:
        if not self.low <= self.likely <= self.high:
            raise ValueError("a range needs low <= likely <= high")
        return self


class End(StrEnum):
    """A point of a range."""

    LOW = "low"
    LIKELY = "likely"
    HIGH = "high"


class AmountRange(Range):
    low: Amount
    likely: Amount
    high: Amount


class ShareRange(Range):
    low: Share
    likely: Share
    high: Share


class MeasureKind(StrEnum):
    PATCHING = "patching"
    SEGMENTATION = "segmentation"
    MONITORING = "monitoring"
    OTHER = "other"


class Assumption(Part):
    id: Id
    statement: Statement
    # Where it comes from: a report, a measurement, or somebody's judgement.
    basis: Statement


class Threat(Part):
    id: Id
    name: Name
    # The expected loss if none of the measures is taken.
    loss: AmountRange
    assumption: Id
    least_reduction: Share | None = None


class Measure(Part):
    id: Id
    name: Name
    kind: MeasureKind
    cost: Amount


class Effect(Part):
    """An arrow of the causal graph: the measure takes this share off the loss of the threat."""

    measure: Id
    threat: Id
    reduction: ShareRange
    assumption: Id


class Limits(Part):
    budget: Amount | None = None
    required: Annotated[tuple[Id, ...], Field(max_length=MAX_MEASURES)] = ()
    # At most one measure of each group can be taken.
    exclusive: Annotated[
        tuple[Annotated[tuple[Id, ...], Field(min_length=2, max_length=MAX_MEASURES)], ...],
        Field(max_length=MAX_MEASURES),
    ] = ()


class Scenario(Part):
    title: Name
    question: Statement
    loss_unit: Name
    cost_unit: Name
    assumptions: Annotated[tuple[Assumption, ...], Field(max_length=MAX_ASSUMPTIONS)]
    threats: Annotated[tuple[Threat, ...], Field(min_length=1, max_length=MAX_THREATS)]
    measures: Annotated[tuple[Measure, ...], Field(min_length=1, max_length=MAX_MEASURES)]
    effects: Annotated[tuple[Effect, ...], Field(max_length=MAX_MEASURES * MAX_THREATS)]
    limits: Limits = Limits()

    @model_validator(mode="after")
    def _complete(self) -> Self:
        if not self.effects:
            raise ValueError("a scenario needs a causal graph: at least one effect of a measure on a threat")
        check_parts(
            assumptions=self.assumptions,
            used={threat.assumption for threat in self.threats}
            | {effect.assumption for effect in self.effects},
            others={"threat": self.threats, "measure": self.measures},
        )
        pairs = [(effect.measure, effect.threat) for effect in self.effects]
        _refuse(f"the effect of {' on '.join(pair)} is there twice" for pair in _repeated(pairs))
        measures = {effect.measure for effect in self.effects}.union(
            self.limits.required, *self.limits.exclusive
        )
        threats = {effect.threat for effect in self.effects}
        _refuse(
            f"there is no measure {name}" for name in sorted(measures - {item.id for item in self.measures})
        )
        _refuse(f"there is no threat {name}" for name in sorted(threats - {item.id for item in self.threats}))
        return self


class _Named(Protocol):
    @property
    def id(self) -> str: ...


def check_parts(
    *, assumptions: Sequence[Assumption], used: Set[str], others: Mapping[str, Sequence[_Named]]
) -> None:
    """Refuse a model without stated assumptions, or whose parts do not fit together."""
    if not assumptions:
        raise ValueError("a scenario needs stated assumptions")
    for kind, items in {"assumption": assumptions, **others}.items():
        _refuse(f"the {kind} {name} is there twice" for name in _repeated([item.id for item in items]))
    stated = {item.id for item in assumptions}
    _refuse(f"there is no assumption {name}" for name in sorted(used - stated))
    _refuse(f"nothing rests on the assumption {name}" for name in sorted(stated - used))


def _repeated[T](items: Sequence[T]) -> list[T]:
    return [item for item, count in Counter(items).items() if count > 1]


def _refuse(problems: Iterable[str]) -> None:
    if text := "; ".join(problems):
        raise ValueError(text)
