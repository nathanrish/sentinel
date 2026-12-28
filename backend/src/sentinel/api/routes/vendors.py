"""Vendors and products that exploited CVEs affect, with their different names merged."""

from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel, ConfigDict

from sentinel.api.caching import shared_cache
from sentinel.api.dependencies import SessionDep
from sentinel.api.errors import Problem
from sentinel.intelligence import vendors
from sentinel.intelligence.naming import MergeMethod

router = APIRouter(prefix="/vendors", tags=["vendors"], dependencies=[Depends(shared_cache())])

_MAX_ID = 2**63 - 1
VendorId = Annotated[int, Path(ge=1, le=_MAX_ID)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=100_000)]


class CountedEntity(BaseModel):
    """A vendor or product."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    # Exploited CVEs that any source links to it.
    cve_count: int
    # Those among them that CISA lists under it.
    kev_count: int


class VendorPage(BaseModel):
    items: list[CountedEntity]
    total: int
    limit: int
    offset: int


class OtherName(BaseModel):
    """A name that some source uses for the vendor, and why it is taken to mean the same."""

    name: str
    # "spelling" for a rule, "review" for a person's decision.
    method: MergeMethod
    reason: str
    source_url: str | None
    merged_at: datetime


class VendorDetail(BaseModel):
    # Differs from the ID asked for when that one belongs to another name of the vendor.
    id: int
    name: str
    other_names: list[OtherName]
    products: list[CountedEntity]


class ExploitedVulnerability(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    cve_id: str
    name: str
    date_added: date


class ExploitedVulnerabilityPage(BaseModel):
    items: list[ExploitedVulnerability]
    total: int
    limit: int
    offset: int


class NamedEntity(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class AffectedEntity(BaseModel):
    """What a source says that a CVE affects."""

    model_config = ConfigDict(from_attributes=True)

    vendor: NamedEntity
    # Null if the source names the vendor alone.
    product: NamedEntity | None
    # What the source wrote.
    vendor_spelling: str
    product_spelling: str | None
    source_id: str
    source_name: str


@router.get("")
def get_vendors(
    session: SessionDep,
    search: Annotated[str | None, Query(max_length=100)] = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> VendorPage:
    """List the vendors with exploited CVEs, those that CISA lists most often first."""
    items, total = vendors.list_vendors(
        session, search.strip() if search else None, limit=limit, offset=offset
    )
    return VendorPage(
        items=[CountedEntity.model_validate(item) for item in items], total=total, limit=limit, offset=offset
    )


@router.get("/{vendor_id}", responses={404: {"model": Problem}})
def get_vendor(session: SessionDep, vendor_id: VendorId) -> VendorDetail:
    vendor = _find(session, vendor_id)
    return VendorDetail(
        id=vendor.id,
        name=vendor.name,
        other_names=[
            OtherName(
                name=name,
                method=MergeMethod(merge.method),
                reason=merge.reason,
                source_url=merge.source_url,
                merged_at=merge.merged_at,
            )
            for name, merge in vendors.list_spellings(session, vendor.id)
        ],
        products=[CountedEntity.model_validate(item) for item in vendors.list_products(session, vendor.id)],
    )


@router.get("/{vendor_id}/vulnerabilities", responses={404: {"model": Problem}})
def get_vendor_vulnerabilities(
    session: SessionDep,
    vendor_id: VendorId,
    product_id: Annotated[int | None, Query(ge=1, le=_MAX_ID)] = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> ExploitedVulnerabilityPage:
    """List the exploited CVEs that a source links to a vendor or one of its products, newest first."""
    vendor = _find(session, vendor_id)
    rows, total = vendors.list_vulnerabilities(session, vendor.id, product_id, limit=limit, offset=offset)
    return ExploitedVulnerabilityPage(
        items=[ExploitedVulnerability.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def _find(session: SessionDep, vendor_id: int) -> vendors.NamedEntity:
    vendor = vendors.get_vendor(session, vendor_id)
    if vendor is None:
        raise HTTPException(404, "SENTINEL has no vendor with this ID.")
    return vendor
