"""What a scenario is: threats, measures, and the assumed effects of one on the other."""

from collections import Counter
from collections.abc import Iterable, Iterator
from enum import StrEnum
from typing import Annotated, Self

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


class _Part(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class _Range(_Part):
    low: float
    likely: float
    high: float

    @model_validator(mode="after")
    def _in_order(self) -> Self:
        if not self.low <= self.likely <= self.high:
            raise ValueError("a range needs low <= likely <= high")
        return self


class AmountRange(_Range):
    low: Amount
    likely: Amount
    high: Amount


class ShareRange(_Range):
    low: Share
    likely: Share
    high: Share


class MeasureKind(StrEnum):
    PATCHING = "patching"
    SEGMENTATION = "segmentation"
    MONITORING = "monitoring"
    OTHER = "other"


class Assumption(_Part):
    id: Id
    statement: Statement
    # Where it comes from: a report, a measurement, or somebody's judgement.
    basis: Statement


class Threat(_Part):
    id: Id
    name: Name
    # The expected loss if none of the measures is taken.
    loss: AmountRange
    assumption: Id
    least_reduction: Share | None = None


class Measure(_Part):
    id: Id
    name: Name
    kind: MeasureKind
    cost: Amount


class Effect(_Part):
    """An arrow of the causal graph: the measure takes this share off the loss of the threat."""

    measure: Id
    threat: Id
    reduction: ShareRange
    assumption: Id


class Limits(_Part):
    budget: Amount | None = None
    required: Annotated[tuple[Id, ...], Field(max_length=MAX_MEASURES)] = ()
    # At most one measure of each group can be taken.
    exclusive: Annotated[
        tuple[Annotated[tuple[Id, ...], Field(min_length=2, max_length=MAX_MEASURES)], ...],
        Field(max_length=MAX_MEASURES),
    ] = ()


class Scenario(_Part):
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
        if problems := list(self._problems()):
            raise ValueError("; ".join(problems))
        return self

    def _problems(self) -> Iterator[str]:
        if not self.effects:
            yield "a scenario needs a causal graph: at least one effect of a measure on a threat"
        if not self.assumptions:
            yield "a scenario needs stated assumptions"
        yield from _repeated("assumption", (item.id for item in self.assumptions))
        yield from _repeated("threat", (item.id for item in self.threats))
        yield from _repeated("measure", (item.id for item in self.measures))
        yield from _repeated("effect", (f"{item.measure} on {item.threat}" for item in self.effects))
        yield from self._unknown_ids()

    def _unknown_ids(self) -> Iterator[str]:
        assumptions = {item.id for item in self.assumptions}
        used = {threat.assumption for threat in self.threats} | {effect.assumption for effect in self.effects}
        measures = {item.id for item in self.measures}
        named = {item.measure for item in self.effects}.union(self.limits.required, *self.limits.exclusive)
        for kind, unknown in (
            ("assumption", used - assumptions),
            ("measure", named - measures),
            ("threat", {item.threat for item in self.effects} - {item.id for item in self.threats}),
        ):
            yield from (f"there is no {kind} {name}" for name in sorted(unknown))
        yield from (f"nothing rests on the assumption {name}" for name in sorted(assumptions - used))


def _repeated(kind: str, ids: Iterable[str]) -> Iterator[str]:
    yield from (f"the {kind} {name} is there twice" for name, count in Counter(ids).items() if count > 1)
