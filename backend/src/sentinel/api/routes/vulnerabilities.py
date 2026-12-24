"""Vulnerabilities and the evidence behind them."""

from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path, Query
from pydantic import BaseModel, ConfigDict, Field

from sentinel.api.dependencies import SessionDep
from sentinel.api.errors import Problem
from sentinel.intelligence.models import KevEntryRow
from sentinel.intelligence.queries import KevFilter, get_kev_entry, list_kev_entries
from sentinel.provenance.domain import Classification
from sentinel.provenance.queries import list_evidence

router = APIRouter(prefix="/vulnerabilities", tags=["vulnerabilities"])

CveId = Annotated[str, Path(pattern=r"^CVE-\d{4}-\d{4,}$", max_length=30)]


class KevSummary(BaseModel):
    vendor: str
    product: str
    date_added: date
    due_date: date | None
    # The source says "Known" or "Unknown". It never says "no".
    ransomware_use: Literal["known", "unknown"]
    listed: bool


class KevDetail(KevSummary):
    description: str
    required_action: str
    cwes: list[str]
    notes: str
    first_observed_at: datetime
    removed_at: datetime | None


class VulnerabilitySummary(BaseModel):
    cve_id: str
    name: str
    kev: KevSummary


class VulnerabilityDetail(BaseModel):
    cve_id: str
    name: str
    kev: KevDetail


class VulnerabilityPage(BaseModel):
    items: list[VulnerabilitySummary]
    total: int
    limit: int
    offset: int


class EvidenceEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    event_type: str
    event_time: datetime | None
    observed_at: datetime
    classification: Classification
    source_name: str
    source_url: str
    retrieved_at: datetime
    content_sha256: str


def _kev_summary(row: KevEntryRow) -> KevSummary:
    return KevSummary(
        vendor=row.vendor,
        product=row.product,
        date_added=row.date_added,
        due_date=row.due_date,
        ransomware_use="known" if row.known_ransomware_use else "unknown",
        listed=row.removed_at is None,
    )


class VulnerabilityQuery(BaseModel):
    search: str | None = Field(default=None, max_length=100)
    ransomware_only: bool = False
    added_from: date | None = None
    added_to: date | None = None
    include_removed: bool = False
    limit: int = Field(default=25, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=1_000_000)


@router.get("")
def get_vulnerabilities(
    session: SessionDep, query: Annotated[VulnerabilityQuery, Query()]
) -> VulnerabilityPage:
    """List vulnerabilities known to be exploited, newest first."""
    criteria = KevFilter(
        search=query.search.strip() if query.search else None,
        ransomware_only=query.ransomware_only,
        added_from=query.added_from,
        added_to=query.added_to,
        include_removed=query.include_removed,
    )
    rows, total = list_kev_entries(session, criteria, query.limit, query.offset)
    items = [VulnerabilitySummary(cve_id=row.cve_id, name=row.name, kev=_kev_summary(row)) for row in rows]
    return VulnerabilityPage(items=items, total=total, limit=query.limit, offset=query.offset)


@router.get("/{cve_id}", responses={404: {"model": Problem}})
def get_vulnerability(session: SessionDep, cve_id: CveId) -> VulnerabilityDetail:
    row = get_kev_entry(session, cve_id)
    if row is None:
        raise HTTPException(404, "SENTINEL has no record of this CVE.")
    detail = KevDetail(
        **_kev_summary(row).model_dump(),
        description=row.description,
        required_action=row.required_action,
        cwes=row.cwes,
        notes=row.notes,
        first_observed_at=row.first_observed_at,
        removed_at=row.removed_at,
    )
    return VulnerabilityDetail(cve_id=row.cve_id, name=row.name, kev=detail)


@router.get("/{cve_id}/evidence", responses={404: {"model": Problem}})
def get_vulnerability_evidence(session: SessionDep, cve_id: CveId) -> list[EvidenceEntry]:
    """List every stored event about a CVE with its source, newest first."""
    items = list_evidence(session, "cve", cve_id)
    if not items:
        raise HTTPException(404, "SENTINEL has no record of this CVE.")
    return [EvidenceEntry.model_validate(item) for item in items]
