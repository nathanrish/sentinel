"""Vulnerabilities and the evidence behind them."""

from collections.abc import Collection
from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from sentinel.api.caching import shared_cache
from sentinel.api.dependencies import SessionDep
from sentinel.api.errors import Problem
from sentinel.api.routes.attack import TechniqueClaim, technique_claim
from sentinel.api.routes.vendors import AffectedEntity
from sentinel.intelligence import attack_queries, technique_claims, vendors
from sentinel.intelligence.domain import CvssScore, EpssScore, NvdAnalysis, Severity, Weakness
from sentinel.intelligence.models import CveRecordRow, KevEntryRow
from sentinel.intelligence.queries import (
    Vulnerability,
    VulnerabilityFilter,
    current_epss,
    find_vulnerabilities,
    get_epss_history,
    get_nvd_analysis,
    get_vulnerability,
    list_vulnerabilities,
)
from sentinel.provenance.domain import Classification
from sentinel.provenance.queries import list_evidence

router = APIRouter(
    prefix="/vulnerabilities", tags=["vulnerabilities"], dependencies=[Depends(shared_cache())]
)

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


class Score(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    provider: str
    version: str
    score: float
    severity: Severity
    vector: str


class MainScore(BaseModel):
    """The issuer's score if it gave one, otherwise another provider's."""

    provider: str
    version: str
    score: float
    severity: Severity


class EpssEstimate(BaseModel):
    """FIRST's estimate of the probability that a CVE is exploited within 30 days."""

    model_config = ConfigDict(from_attributes=True)

    score: float
    percentile: float
    day: date
    model_version: str


class EpssHistoryPoint(BaseModel):
    """A score that holds until the next point. Null from the day on which it was no longer given."""

    model_config = ConfigDict(from_attributes=True)

    day: date
    score: float | None
    model_version: str


class VulnerabilitySummary(BaseModel):
    cve_id: str
    name: str
    products: str | None
    published_at: datetime | None
    # Withdrawn by its issuer. Null when the CVE List has not been collected.
    rejected: bool | None
    score: MainScore | None
    epss: EpssEstimate | None
    kev: KevSummary | None


class WeaknessClaim(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    provider: str
    cwe_id: str


class StatusChange(BaseModel):
    at: str
    status: str


class AffectedVersion(BaseModel):
    version: str = ""
    status: str
    less_than: str | None = None
    less_than_or_equal: str | None = None
    type: str | None = None
    changes: list[StatusChange] = []


class AffectedProduct(BaseModel):
    provider: str
    vendor: str | None = None
    product: str | None = None
    package: str | None = None
    platforms: list[str] = []
    default_status: str
    versions: list[AffectedVersion] = []


class CveDetail(BaseModel):
    """The CVE List's record of a CVE."""

    issuer: str
    # Null when this record is older than the period kept in full. The official record has the text.
    description: str | None
    updated_at: datetime
    scores: list[Score]
    # Why there is no score, if there is none.
    no_score_reason: str | None
    weaknesses: list[WeaknessClaim]
    # Null for the same reason as the description.
    affected: list[AffectedProduct] | None
    references: list[str] | None
    record_url: str
    retrieved_at: datetime
    content_sha256: str


class NvdDetail(BaseModel):
    """What NVD itself adds to a CVE. Scores that it repeats from others are in the CVE record."""

    # In NVD's words. NVD may not have analysed the CVE, and may never do so.
    status: str
    updated_at: datetime
    scores: list[Score]
    # Why there is no score, if there is none.
    no_score_reason: str | None
    cwe_ids: list[str]
    record_url: str


class VulnerabilityDetail(BaseModel):
    cve_id: str
    name: str
    published_at: datetime | None
    rejected: bool | None
    score: MainScore | None
    epss: EpssEstimate | None
    kev: KevDetail | None
    # Null when the CVE List has no record of it, or has not been collected.
    record: CveDetail | None
    # Null when NVD has no record of it, or has not been collected.
    nvd: NvdDetail | None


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


def _main_score(record: CveRecordRow | None) -> MainScore | None:
    if record is None or record.cvss_score is None:
        return None
    return MainScore.model_validate(
        {
            "provider": record.cvss_provider,
            "version": record.cvss_version,
            "score": record.cvss_score,
            "severity": record.cvss_severity,
        }
    )


def _summary(item: Vulnerability, epss: EpssScore | None) -> VulnerabilitySummary:
    kev, record = item.kev, item.record
    return VulnerabilitySummary(
        cve_id=_identity(item).cve_id,
        name=_identity(item).name,
        products=record.products if record else None,
        published_at=record.published_at if record else None,
        rejected=record.rejected if record else None,
        score=_main_score(record),
        epss=EpssEstimate.model_validate(epss) if epss else None,
        kev=_kev_summary(kev) if kev else None,
    )


def summaries(session: Session, cve_ids: Collection[str]) -> dict[str, VulnerabilitySummary]:
    """By CVE ID. An unknown one is left out."""
    epss = current_epss(session, cve_ids)
    return {
        cve_id: _summary(item, epss.get(cve_id))
        for cve_id, item in find_vulnerabilities(session, cve_ids).items()
    }


def _identity(item: Vulnerability) -> KevEntryRow | CveRecordRow:
    """The row that names the CVE. CISA's names are shorter and always present."""
    row = item.kev or item.record
    if row is None:
        raise ValueError("a vulnerability needs a KEV entry or a CVE record")
    return row


def _kev_detail(row: KevEntryRow) -> KevDetail:
    return KevDetail(
        **_kev_summary(row).model_dump(),
        description=row.description,
        required_action=row.required_action,
        cwes=row.cwes,
        notes=row.notes,
        first_observed_at=row.first_observed_at,
        removed_at=row.removed_at,
    )


def _cve_detail(row: CveRecordRow) -> CveDetail:
    details = row.details
    return CveDetail(
        issuer=row.issuer,
        description=row.description,
        updated_at=row.updated_at,
        scores=[Score.model_validate(CvssScore(*values)) for values in row.scores],
        no_score_reason=None if row.scores else "No provider in the CVE List has scored this CVE.",
        weaknesses=[WeaknessClaim.model_validate(Weakness(*values)) for values in row.weaknesses],
        affected=(
            [AffectedProduct.model_validate(item) for item in details["affected"]] if details else None
        ),
        references=details["references"] if details else None,
        record_url=f"https://www.cve.org/CVERecord?id={row.cve_id}",
        retrieved_at=row.retrieved_at,
        content_sha256=row.content_sha256.hex(),
    )


def _nvd_detail(analysis: NvdAnalysis) -> NvdDetail:
    return NvdDetail(
        status=analysis.status,
        updated_at=analysis.updated_at,
        scores=[Score.model_validate(score) for score in analysis.scores],
        no_score_reason=(
            None
            if analysis.scores
            else f'NVD has given no score of its own. Its status is "{analysis.status}".'
        ),
        cwe_ids=list(analysis.cwe_ids),
        record_url=f"https://nvd.nist.gov/vuln/detail/{analysis.cve_id}",
    )


class VulnerabilityQuery(BaseModel):
    # "exploited" lists what CISA has in KEV, newest listing first. "all" lists every CVE, newest first.
    scope: Literal["exploited", "all"] = "exploited"
    search: str | None = Field(default=None, max_length=100)
    severity: Severity | None = None
    cwe: str | None = Field(default=None, pattern=r"^CWE-\d{1,5}$")
    published_from: date | None = None
    published_to: date | None = None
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
    """List vulnerabilities, by default only those known to be exploited."""
    criteria = VulnerabilityFilter(
        exploited_only=query.scope == "exploited",
        search=query.search.strip() if query.search else None,
        severity=query.severity,
        cwe_id=query.cwe,
        published_from=query.published_from,
        published_to=query.published_to,
        ransomware_only=query.ransomware_only,
        added_from=query.added_from,
        added_to=query.added_to,
        include_removed=query.include_removed,
    )
    rows, total = list_vulnerabilities(session, criteria, query.limit, query.offset)
    epss = current_epss(session, [_identity(row).cve_id for row in rows])
    return VulnerabilityPage(
        items=[_summary(row, epss.get(_identity(row).cve_id)) for row in rows],
        total=total,
        limit=query.limit,
        offset=query.offset,
    )


@router.get("/{cve_id}", responses={404: {"model": Problem}})
def get_one_vulnerability(session: SessionDep, cve_id: CveId) -> VulnerabilityDetail:
    item = get_vulnerability(session, cve_id)
    if item is None:
        raise HTTPException(404, "SENTINEL has no record of this CVE.")
    nvd = get_nvd_analysis(session, cve_id)
    summary = _summary(item, current_epss(session, [cve_id]).get(cve_id))
    return VulnerabilityDetail(
        cve_id=summary.cve_id,
        name=summary.name,
        published_at=summary.published_at,
        rejected=summary.rejected,
        score=summary.score,
        epss=summary.epss,
        kev=_kev_detail(item.kev) if item.kev else None,
        record=_cve_detail(item.record) if item.record else None,
        nvd=_nvd_detail(nvd) if nvd else None,
    )


@router.get("/{cve_id}/epss", responses={404: {"model": Problem}})
def get_vulnerability_epss_history(session: SessionDep, cve_id: CveId) -> list[EpssHistoryPoint]:
    """List the days on which the EPSS score or its model changed, oldest first, and the latest day."""
    points = get_epss_history(session, cve_id)
    if not points and get_vulnerability(session, cve_id) is None:
        raise HTTPException(404, "SENTINEL has no record of this CVE.")
    return [EpssHistoryPoint.model_validate(point) for point in points]


@router.get("/{cve_id}/techniques", responses={404: {"model": Problem}})
def get_vulnerability_techniques(session: SessionDep, cve_id: CveId) -> list[TechniqueClaim]:
    """List the ATT&CK techniques that a source links to a CVE. Most CVEs have none."""
    release = next(iter(attack_queries.list_releases(session)), None)
    claims = technique_claims.list_for_cve(session, release, cve_id)
    if not claims and get_vulnerability(session, cve_id) is None:
        raise HTTPException(404, "SENTINEL has no record of this CVE.")
    return [technique_claim(claim) for claim in claims]


@router.get("/{cve_id}/affected", responses={404: {"model": Problem}})
def get_vulnerability_affected(session: SessionDep, cve_id: CveId) -> list[AffectedEntity]:
    """List the vendors and products of an exploited CVE. Empty for a CVE that CISA does not list."""
    items = vendors.list_affected(session, [cve_id])
    if not items and get_vulnerability(session, cve_id) is None:
        raise HTTPException(404, "SENTINEL has no record of this CVE.")
    return [AffectedEntity.model_validate(item) for item in items]


@router.get("/{cve_id}/evidence", responses={404: {"model": Problem}})
def get_vulnerability_evidence(session: SessionDep, cve_id: CveId) -> list[EvidenceEntry]:
    """List every stored event about a CVE with its source, newest first."""
    items = list_evidence(session, "cve", cve_id)
    if not items and get_vulnerability(session, cve_id) is None:
        raise HTTPException(404, "SENTINEL has no record of this CVE.")
    return [EvidenceEntry.model_validate(item) for item in items]
