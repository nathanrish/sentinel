"""SENTINEL Q: standards, deadlines and the exposure of algorithms to quantum computers."""

import uuid
from datetime import UTC, date, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from sentinel.accounts import service as accounts
from sentinel.accounts.domain import Outcome
from sentinel.api.access import AnalystDep, WriterDep, action_name
from sentinel.api.caching import shared_cache
from sentinel.api.dependencies import SessionDep
from sentinel.api.errors import Problem
from sentinel.quantum import domain, inventory, planning, standards, store
from sentinel.quantum.domain import Exposure, Purpose
from sentinel.quantum.inventory import CycloneDx, Inventory
from sentinel.quantum.planning import PlanningAssumptions, Verdict
from sentinel.quantum.standards import Status
from sentinel.quantum.store import Authorisation, Label

router = APIRouter(prefix="/quantum", tags=["quantum"])

_GUARDED: dict[int | str, dict[str, Any]] = {401: {"model": Problem}, 403: {"model": Problem}}
_NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"model": Problem}}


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


@router.get("/standards", dependencies=[Depends(shared_cache())])
def get_standards() -> StandardsCatalogue:
    """List the post-quantum standards and the deadlines for moving to them, with their sources."""
    return StandardsCatalogue(
        checked_on=standards.CHECKED_ON,
        standards=[QuantumStandard.model_validate(item) for item in standards.STANDARDS],
        deadlines=[QuantumDeadline.model_validate(item) for item in standards.DEADLINES],
    )


@router.get("/exposure", dependencies=[Depends(shared_cache())])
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


class InventorySummary(_View):
    id: uuid.UUID
    name: str
    owner: str
    author: str
    at: datetime
    systems: int
    assets: int
    # The share of the expected facts that the bill states. Null without any asset.
    completeness: float | None


class CryptoInventory(_View):
    id: uuid.UUID
    name: str
    owner: str
    authorisation: Authorisation
    author: str
    at: datetime
    inventory: Inventory


class NewInventory(BaseModel):
    name: Label
    owner: Label
    # Who allowed the inventory. Without it nothing is imported.
    authorisation: Authorisation
    bill: Annotated[dict[str, Any], Field(description="A CycloneDX 1.6 or 1.7 bill of materials in JSON")]


class YearMargin(_View):
    """The years left to start the move. Negative if it should have started already."""

    low: float
    high: float


class MigrationStep(_View):
    system: str
    purposes: list[Purpose]
    # Null if something needed for it is unknown.
    margin: YearMargin | None
    verdict: Verdict
    # Systems of this plan that have to move before it.
    after: list[str]
    # Steps with the same number can go on at the same time.
    wave: int


class QuantumMigrationPlan(BaseModel):
    assumptions: PlanningAssumptions
    model_assumptions: list[str]
    # Empty if there is a cycle.
    steps: list[MigrationStep]
    # Systems that each need the next one, with the first again at the end. They have to move together.
    # Some of them may not have to move and only link the others.
    cycle: list[str]
    # Systems with cryptography that is too weak already. To be replaced now, whatever the plan says.
    weak_today: list[str]
    # Systems whose cryptography the inventory leaves open, in full or in part. They are not safe.
    to_clarify: list[str]
    # Vulnerable, weak or unknown assets that the inventory ties to no system, so that no step covers them.
    unplaced: list[str]


# An inventory shows where a system is weak. Viewers don't see it: any Google account can become one.
@router.get("/inventories", responses=_GUARDED)
def list_inventories(session: SessionDep, _: AnalystDep) -> list[InventorySummary]:
    """List the imported inventories, newest first."""
    return [
        InventorySummary(
            id=item.id,
            name=item.name,
            owner=item.owner,
            author=item.author,
            at=item.at,
            systems=len(item.inventory.systems),
            assets=len(item.inventory.assets),
            completeness=item.inventory.completeness,
        )
        for item in store.list_all(session)
    ]


@router.get("/inventories/{inventory_id}", responses=_GUARDED | _NOT_FOUND)
def get_inventory(session: SessionDep, inventory_id: uuid.UUID, _: AnalystDep) -> CryptoInventory:
    """Show an inventory: every system, the cryptography it uses and what is unknown."""
    return CryptoInventory.model_validate(_find(session, inventory_id))


@router.post("/inventories", status_code=201, responses=_GUARDED)
def import_inventory(
    new: NewInventory, request: Request, member: AnalystDep, writer: WriterDep
) -> CryptoInventory:
    """Import a CycloneDX bill of materials of a system whose owner allowed it."""
    now = datetime.now(UTC)
    if not new.authorisation.covers(now.date()):
        raise HTTPException(422, "The authorisation does not cover today.")
    found = _read(new.bill)
    subject = store.Subject(new.name, new.owner, new.authorisation)
    inventory_id = store.add(writer, subject, found, account_id=member.id, now=now)
    accounts.record(
        writer,
        member,
        action_name(request),
        Outcome.DONE,
        # Without the name, which could say more than the log should.
        target=f"inventory {inventory_id}",
        request_id=request.state.request_id,
        now=now,
    )
    return CryptoInventory(
        id=inventory_id,
        name=new.name,
        owner=new.owner,
        authorisation=new.authorisation,
        author=member.name,
        at=now,
        inventory=found,
    )


@router.post("/inventories/{inventory_id}/plan", responses=_GUARDED | _NOT_FOUND)
def plan_migration(
    session: SessionDep, inventory_id: uuid.UUID, assumptions: PlanningAssumptions, _: AnalystDep
) -> QuantumMigrationPlan:
    """Order the systems that have to move, under the given assumptions. Nothing is saved."""
    try:
        found = planning.plan(_find(session, inventory_id).inventory, assumptions)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    return QuantumMigrationPlan(
        assumptions=assumptions,
        model_assumptions=list(planning.MODEL_ASSUMPTIONS),
        steps=[MigrationStep.model_validate(step) for step in found.steps],
        cycle=list(found.cycle),
        weak_today=list(found.weak_today),
        to_clarify=list(found.to_clarify),
        unplaced=list(found.unplaced),
    )


def _find(session: SessionDep, inventory_id: uuid.UUID) -> store.Imported:
    found = store.find(session, inventory_id)
    if found is None:
        raise HTTPException(404, "There is no such inventory.")
    return found


def _read(bill: dict[str, Any]) -> Inventory:
    try:
        return inventory.read(CycloneDx.model_validate(bill))
    except ValidationError as error:
        first = error.errors()[0]
        place = ".".join(str(part) for part in first["loc"])
        raise HTTPException(422, f"The bill of materials cannot be read. {place}: {first['msg']}") from error
    except ValueError as error:
        raise HTTPException(422, f"The bill of materials cannot be read: {error}.") from error
