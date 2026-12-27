"""SENTINEL Q: standards, deadlines and the exposure of algorithms to quantum computers."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict

from sentinel.quantum import domain, standards
from sentinel.quantum.domain import Exposure, Purpose
from sentinel.quantum.standards import Status

router = APIRouter(prefix="/quantum", tags=["quantum"])


class _View(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class QuantumStandard(_View):
    id: str
    algorithm: str
    title: str
    purpose: Purpose
    status: Status
    authority: str
    url: str
    # Null while it is in development.
    published_on: date | None


class QuantumDeadline(_View):
    id: str
    by: date
    statement: str
    # Whom it binds. For everyone else it is a hint at most.
    binds: str
    authority: str
    source: str
    url: str


class StandardsCatalogue(BaseModel):
    # The day on which every entry was last compared with its source.
    checked_on: date
    standards: list[QuantumStandard]
    # In the order of their dates.
    deadlines: list[QuantumDeadline]


class AlgorithmExposure(_View):
    name: str
    exposure: Exposure
    # What the public-key algorithms can be used for. Both if the name leaves it open.
    purposes: list[Purpose]
    # The parts of the name that were not understood.
    not_understood: list[str]


@router.get("/standards")
def get_standards() -> StandardsCatalogue:
    """List the post-quantum standards and the deadlines for moving to them, with their sources."""
    return StandardsCatalogue(
        checked_on=standards.CHECKED_ON,
        standards=[QuantumStandard.model_validate(item) for item in standards.STANDARDS],
        deadlines=[QuantumDeadline.model_validate(item) for item in standards.DEADLINES],
    )


@router.get("/exposure")
def get_exposure(
    name: Annotated[
        list[str],
        Query(min_length=1, max_length=50, description="Names of algorithms or cipher suites"),
    ],
) -> list[AlgorithmExposure]:
    """Say which algorithms a quantum computer would break, judged from their names alone."""
    found = [(item[:200], domain.classify(item[:200])) for item in name]
    return [
        AlgorithmExposure(
            name=item,
            exposure=result.exposure,
            purposes=list(result.purposes),
            not_understood=list(result.not_understood),
        )
        for item, result in found
    ]
