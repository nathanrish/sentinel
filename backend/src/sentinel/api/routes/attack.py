"""MITRE ATT&CK, by release."""

from collections.abc import Iterable, Mapping
from datetime import datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from sentinel.api.caching import shared_cache
from sentinel.api.dependencies import SessionDep
from sentinel.api.errors import Problem
from sentinel.intelligence import actor_names, attack_queries, technique_claims
from sentinel.intelligence.attack_queries import AttackFilter, RelatedObject
from sentinel.intelligence.domain import AttackKind, AttackRelationshipType, TechniqueClaimType
from sentinel.intelligence.models import AttackObjectRow, AttackReferenceRow, AttackReleaseRow
from sentinel.intelligence.technique_claims import Claim
from sentinel.provenance.domain import Classification

# A release changes a few times a year, and every address answers for one release or the newest.
_RELEASE = [Depends(shared_cache(fresh=timedelta(hours=1), stale=timedelta(days=1)))]

router = APIRouter(prefix="/attack", tags=["attack"], dependencies=[Depends(shared_cache())])

AttackId = Annotated[str, Path(pattern=r"^[A-Z]{1,2}\d{4}(\.\d{3})?$")]
# The newest loaded release unless another one is named.
Version = Annotated[str | None, Query(pattern=r"^\d{1,3}\.\d{1,3}$")]


class AttackRelease(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version: str
    released_at: datetime
    retrieved_at: datetime
    source_url: str
    copyright: str


class AttackLink(BaseModel):
    """Enough to name an object and to open it."""

    model_config = ConfigDict(from_attributes=True)

    kind: AttackKind
    attack_id: str
    name: str


class AttackSummary(AttackLink):
    aliases: list[str]
    tactics: list[str]
    platforms: list[str]
    revoked: bool
    deprecated: bool


class AttackPage(BaseModel):
    # Null when no release has been loaded.
    release: AttackRelease | None
    items: list[AttackSummary]
    total: int
    limit: int
    offset: int


class MatrixTechnique(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    attack_id: str
    name: str
    tactics: list[str]
    # Groups that a source says use the technique or one of its sub-techniques.
    groups: int


class AttackMatrix(BaseModel):
    # Null when no release has been loaded.
    release: AttackRelease | None
    tactics: list[AttackLink]
    techniques: list[MatrixTechnique]


class AttackEvidence(BaseModel):
    """A report that supports a statement."""

    model_config = ConfigDict(from_attributes=True)

    name: str
    citation: str
    url: str


class RelatedCount(BaseModel):
    kind: AttackKind
    count: int


class AttackDetail(BaseModel):
    release: AttackRelease
    kind: AttackKind
    attack_id: str
    name: str
    description: str
    aliases: list[str]
    platforms: list[str]
    revoked: bool
    deprecated: bool
    url: str
    updated_at: datetime
    tactics: list[AttackLink]
    parent: AttackLink | None
    # The sub-techniques of a technique, or the techniques of a tactic.
    techniques: list[AttackLink]
    replaced_by: AttackLink | None
    related: list[RelatedCount]
    references: list[AttackEvidence]


class AttackRelation(BaseModel):
    """A relationship as stated by its source, seen from one of its two objects."""

    type: AttackRelationshipType
    # Outgoing when the object that was asked for is the one that uses, mitigates or is attributed.
    direction: Literal["outgoing", "incoming"]
    other: AttackLink
    description: str
    source_name: str
    classification: Classification
    evidence: list[AttackEvidence]


class TechniqueClaim(BaseModel):
    """What a source says about a vulnerability and a technique."""

    cve_id: str
    cve_name: str | None
    type: TechniqueClaimType
    # As the source names it.
    technique_id: str
    # Null when the ATT&CK release does not have it, or none has been loaded.
    technique: AttackLink | None
    # The technique that took its place, if MITRE revoked it.
    replaced_by: AttackLink | None
    # The ATT&CK version that the source used.
    attack_version: str
    comment: str
    report_urls: list[str]
    source_name: str
    source_url: str
    classification: Classification
    observed_at: datetime


class TechniqueClaimPage(BaseModel):
    items: list[TechniqueClaim]
    total: int
    limit: int
    offset: int


class NameClaim(BaseModel):
    """A source's statement that a name belongs to one of its entries."""

    model_config = ConfigDict(from_attributes=True)

    source_name: str
    # The main name of that entry. It may be another group than the one asked about.
    holder: str
    # Null if the entry is not ATT&CK's.
    attack_id: str | None


class ClaimedName(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    claims: list[NameClaim]


class ActorRecord(BaseModel):
    """An entry of another source that shares a name with the group. That does not make them one."""

    source_name: str
    source_url: str
    classification: Classification
    name: str
    aliases: list[str]
    shared_names: list[str]
    # Every ATT&CK group that shares a name with the entry.
    groups: list[AttackLink]
    report_urls: list[str]
    observed_at: datetime


class GroupNames(BaseModel):
    names: list[ClaimedName]
    records: list[ActorRecord]


def technique_claim(claim: Claim) -> TechniqueClaim:
    row = claim.row
    return TechniqueClaim(
        cve_id=row.cve_id,
        cve_name=claim.cve_name,
        type=TechniqueClaimType(row.type),
        technique_id=row.technique_id,
        technique=AttackLink.model_validate(claim.technique) if claim.technique else None,
        replaced_by=AttackLink.model_validate(claim.replaced_by) if claim.replaced_by else None,
        attack_version=row.attack_version,
        comment=row.comment,
        report_urls=row.report_urls,
        source_name=claim.source.name,
        source_url=claim.source.homepage_url,
        classification=Classification(row.classification),
        observed_at=row.observed_at,
    )


def _release(session: Session, version: str | None) -> AttackReleaseRow | None:
    releases = attack_queries.list_releases(session)
    if version is None:
        return releases[0] if releases else None
    found = next((release for release in releases if release.version == version), None)
    if found is None:
        raise HTTPException(404, f"SENTINEL has not loaded ATT&CK {version}.")
    return found


def _find(
    session: Session, version: str | None, kind: AttackKind, attack_id: str
) -> tuple[AttackReleaseRow, AttackObjectRow]:
    release = _release(session, version)
    item = attack_queries.get_object(session, release, kind, attack_id) if release else None
    if release is None or item is None:
        raise HTTPException(404, f"SENTINEL has no ATT&CK {kind} {attack_id} in this release.")
    return release, item


def _links(rows: Iterable[AttackObjectRow]) -> list[AttackLink]:
    return [AttackLink.model_validate(row) for row in rows]


def _evidence(ids: Iterable[int], known: Mapping[int, AttackReferenceRow]) -> list[AttackEvidence]:
    return [AttackEvidence.model_validate(known[item]) for item in ids]


@router.get("/releases", dependencies=_RELEASE)
def get_releases(session: SessionDep) -> list[AttackRelease]:
    """List the loaded releases, newest first."""
    return [AttackRelease.model_validate(row) for row in attack_queries.list_releases(session)]


@router.get("/matrix", responses={404: {"model": Problem}}, dependencies=_RELEASE)
def get_matrix(session: SessionDep, version: Version = None) -> AttackMatrix:
    """Every current technique, without sub-techniques, with its tactics and how many groups use it."""
    release = _release(session, version)
    if release is None:
        return AttackMatrix(release=None, tactics=[], techniques=[])
    return AttackMatrix(
        release=AttackRelease.model_validate(release),
        tactics=_links(attack_queries.list_tactics(session, release)),
        techniques=[
            MatrixTechnique.model_validate(item)
            for item in attack_queries.count_groups_by_technique(session, release)
        ],
    )


class AttackQuery(BaseModel):
    version: str | None = Field(default=None, pattern=r"^\d{1,3}\.\d{1,3}$")
    kind: AttackKind = AttackKind.TECHNIQUE
    search: str | None = Field(default=None, max_length=100)
    tactic: str | None = Field(default=None, pattern=r"^TA\d{4}$")
    include_retired: bool = False
    limit: int = Field(default=25, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=100_000)


@router.get("/objects", responses={404: {"model": Problem}}, dependencies=_RELEASE)
def get_objects(session: SessionDep, query: Annotated[AttackQuery, Query()]) -> AttackPage:
    """List the objects of one kind, by ATT&CK ID."""
    release = _release(session, query.version)
    criteria = AttackFilter(
        kind=query.kind,
        search=query.search.strip() if query.search else None,
        tactic=query.tactic,
        include_retired=query.include_retired,
    )
    rows, total = (
        attack_queries.list_objects(session, release, criteria, query.limit, query.offset)
        if release
        else ([], 0)
    )
    return AttackPage(
        release=AttackRelease.model_validate(release) if release else None,
        items=[AttackSummary.model_validate(row) for row in rows],
        total=total,
        limit=query.limit,
        offset=query.offset,
    )


@router.get("/objects/{kind}/{attack_id}", responses={404: {"model": Problem}}, dependencies=_RELEASE)
def get_object(
    session: SessionDep, kind: AttackKind, attack_id: AttackId, version: Version = None
) -> AttackDetail:
    release, item = _find(session, version, kind, attack_id)

    def named(kind: AttackKind, *ids: str | None) -> list[AttackLink]:
        wanted = [value for value in ids if value]
        return _links(attack_queries.list_by_ids(session, release, kind, wanted)) if wanted else []

    counts = attack_queries.count_related(session, release, item)
    known = attack_queries.references(session, item.reference_ids)
    return AttackDetail(
        release=AttackRelease.model_validate(release),
        kind=kind,
        attack_id=item.attack_id,
        name=item.name,
        description=item.description,
        aliases=item.aliases,
        platforms=item.platforms,
        revoked=item.revoked,
        deprecated=item.deprecated,
        url=item.url,
        updated_at=item.updated_at,
        tactics=named(AttackKind.TACTIC, *item.tactics),
        parent=next(iter(named(AttackKind.TECHNIQUE, item.parent_id)), None),
        techniques=_links(attack_queries.list_techniques(session, release, item)),
        replaced_by=next(iter(named(kind, item.replaced_by)), None),
        related=[RelatedCount(kind=other, count=counts[other]) for other in AttackKind if other in counts],
        references=_evidence(item.reference_ids, known),
    )


@router.get(
    "/objects/{kind}/{attack_id}/relationships", responses={404: {"model": Problem}}, dependencies=_RELEASE
)
def get_relationships(
    session: SessionDep,
    kind: AttackKind,
    attack_id: AttackId,
    *,
    related: Annotated[AttackKind, Query(description="The kind of the objects at the other end")],
    version: Version = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> list[AttackRelation]:
    """List what sources say about an object and others of one kind, with the evidence they give."""
    release, item = _find(session, version, kind, attack_id)
    rows = attack_queries.list_related(session, release, item, related, limit=limit, offset=offset)
    known = attack_queries.references(
        session, {reference for row in rows for reference in row.relationship.reference_ids}
    )
    return [_relation(row, known) for row in rows]


@router.get("/objects/technique/{attack_id}/vulnerabilities", responses={404: {"model": Problem}})
def get_technique_vulnerabilities(
    session: SessionDep,
    attack_id: AttackId,
    *,
    version: Version = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> TechniqueClaimPage:
    """List the CVEs that a source links to a technique, or to one that it took the place of."""
    release, item = _find(session, version, AttackKind.TECHNIQUE, attack_id)
    claims, total = technique_claims.list_for_technique(session, release, item, limit=limit, offset=offset)
    return TechniqueClaimPage(
        items=[technique_claim(claim) for claim in claims], total=total, limit=limit, offset=offset
    )


@router.get("/objects/group/{attack_id}/names", responses={404: {"model": Problem}})
def get_group_names(session: SessionDep, attack_id: AttackId, version: Version = None) -> GroupNames:
    """List a group's names, who uses each of them for whom, and other sources' entries that share one."""
    release, group = _find(session, version, AttackKind.GROUP, attack_id)
    found = actor_names.names_of_group(session, release, group)
    return GroupNames(
        names=[ClaimedName.model_validate(item) for item in found.names],
        records=[
            ActorRecord(
                source_name=item.source.name,
                source_url=item.source.homepage_url,
                classification=Classification(item.row.classification),
                name=item.row.name,
                aliases=item.row.aliases,
                shared_names=list(item.shared_names),
                groups=_links(item.groups),
                report_urls=item.row.report_urls,
                observed_at=item.row.observed_at,
            )
            for item in found.records
        ],
    )


def _relation(row: RelatedObject, known: Mapping[int, AttackReferenceRow]) -> AttackRelation:
    link = row.relationship
    return AttackRelation(
        type=AttackRelationshipType(link.type),
        direction="outgoing" if row.outgoing else "incoming",
        other=AttackLink.model_validate(row.other),
        description=link.description,
        source_name=row.source.name,
        classification=Classification(link.classification),
        evidence=_evidence(link.reference_ids, known),
    )
