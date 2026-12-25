"""Read access to what sources say about CVEs and the techniques behind their use."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from sentinel.intelligence import attack_queries
from sentinel.intelligence.domain import AttackKind
from sentinel.intelligence.models import (
    AttackObjectRow,
    AttackReleaseRow,
    KevEntryRow,
    TechniqueClaimRow,
)
from sentinel.provenance.models import Source


@dataclass(frozen=True, slots=True)
class Claim:
    row: TechniqueClaimRow
    source: Source
    # CISA's name for the CVE.
    cve_name: str | None
    # The technique as the release has it. None if the release does not, or if none is loaded.
    technique: AttackObjectRow | None
    # The technique that took its place, if MITRE revoked it.
    replaced_by: AttackObjectRow | None


def list_for_cve(
    session: Session, release: AttackReleaseRow | None, cve_id: str, moment: datetime | None = None
) -> list[Claim]:
    query = _known(moment).where(TechniqueClaimRow.cve_id == cve_id)
    return _with_techniques(
        session, release, query.order_by(TechniqueClaimRow.type, TechniqueClaimRow.technique_id)
    )


def list_for_technique(
    session: Session,
    release: AttackReleaseRow,
    item: AttackObjectRow,
    moment: datetime | None = None,
    *,
    limit: int,
    offset: int,
) -> tuple[list[Claim], int]:
    """Claims about the technique, and about those that it took the place of. Newest CVE first."""
    replaced = select(AttackObjectRow.attack_id).where(
        AttackObjectRow.in_release(release.number),
        AttackObjectRow.kind == AttackKind.TECHNIQUE,
        AttackObjectRow.replaced_by == item.attack_id,
    )
    names = {item.attack_id, *session.scalars(replaced)}
    query = _known(moment).where(TechniqueClaimRow.technique_id.in_(names))
    total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
    ordered = query.order_by(TechniqueClaimRow.cve_id.desc(), TechniqueClaimRow.type, TechniqueClaimRow.id)
    return _with_techniques(session, release, ordered.limit(limit).offset(offset)), total


type _Claims = Select[TechniqueClaimRow, Source, str | None]


def _known(moment: datetime | None) -> _Claims:
    return (
        select(TechniqueClaimRow, Source, KevEntryRow.name)
        .join(Source, Source.id == TechniqueClaimRow.source_id)
        .outerjoin(KevEntryRow, KevEntryRow.cve_id == TechniqueClaimRow.cve_id)
        .where(TechniqueClaimRow.known_at(moment))
    )


def _with_techniques(session: Session, release: AttackReleaseRow | None, query: _Claims) -> list[Claim]:
    rows = session.execute(query).all()
    known = _techniques(session, release, {row.technique_id for row, _, _ in rows})
    known |= _techniques(session, release, {item.replaced_by for item in known.values() if item.replaced_by})
    claims = []
    for row, source, cve_name in rows:
        technique = known.get(row.technique_id)
        replaced_by = known.get(technique.replaced_by) if technique and technique.replaced_by else None
        claims.append(Claim(row, source, cve_name, technique, replaced_by))
    return claims


def _techniques(
    session: Session, release: AttackReleaseRow | None, ids: set[str]
) -> dict[str, AttackObjectRow]:
    if release is None or not ids:
        return {}
    found: Sequence[AttackObjectRow] = attack_queries.list_by_ids(session, release, AttackKind.TECHNIQUE, ids)
    return {item.attack_id: item for item in found}
