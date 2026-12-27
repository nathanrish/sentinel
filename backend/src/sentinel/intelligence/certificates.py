"""TLS certificates that sources link to malware, and ATT&CK software with the same names (ADR-031)."""

import re
from collections.abc import Collection, Sequence
from dataclasses import dataclass

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session, defer

from sentinel.intelligence.domain import AttackKind
from sentinel.intelligence.models import AttackObjectRow, AttackReleaseRow, CertificateRow
from sentinel.intelligence.naming import fold
from sentinel.provenance.models import Source

_SEPARATORS = re.compile(r"[\s:]+")
# Shorter ones could be a part of a family's name.
_FINGERPRINT = re.compile(r"[0-9a-f]{8,40}")


@dataclass(frozen=True, slots=True)
class Certificate:
    row: CertificateRow
    source: Source
    # Shares a name with the family, which does not make them one.
    software: Sequence[AttackObjectRow]


def list_certificates(
    session: Session,
    release: AttackReleaseRow | None,
    *,
    search: str | None = None,
    software: AttackObjectRow | None = None,
    limit: int,
    offset: int,
) -> tuple[list[Certificate], int]:
    """What is listed now, newest first, and how many there are."""
    conditions: list[ColumnElement[bool]] = [CertificateRow.known_at(None)]
    if search:
        conditions.append(_matches(search))
    if software is not None:
        conditions.append(CertificateRow.family_key.in_(_keys(software)))
    total = session.scalar(select(func.count()).select_from(CertificateRow).where(*conditions)) or 0
    found = session.execute(
        select(CertificateRow, Source)
        .join(Source, Source.id == CertificateRow.source_id)
        .where(*conditions)
        .order_by(CertificateRow.listed_at.desc(), CertificateRow.id)
        .limit(limit)
        .offset(offset)
    ).all()
    families = {row.family_key for row, _ in found if row.family_key}
    named = _software_by_key(session, release, families) if release and families else {}
    return [Certificate(row, source, named.get(row.family_key or "", [])) for row, source in found], total


def _matches(search: str) -> ColumnElement[bool]:
    fingerprint = _SEPARATORS.sub("", search).lower()
    if _FINGERPRINT.fullmatch(fingerprint):
        return CertificateRow.sha1.startswith(fingerprint)
    # The reason also finds entries that name no family.
    by_reason = CertificateRow.reason.icontains(search, autoescape=True)
    key = fold(search)
    return CertificateRow.family_key.contains(key, autoescape=True) | by_reason if key else by_reason


def _software_by_key(
    session: Session, release: AttackReleaseRow, families: Collection[str]
) -> dict[str, list[AttackObjectRow]]:
    items = session.scalars(
        select(AttackObjectRow)
        .where(
            AttackObjectRow.in_release(release.number),
            AttackObjectRow.kind == AttackKind.SOFTWARE,
            AttackObjectRow.revoked.is_(False),
            AttackObjectRow.deprecated.is_(False),
        )
        .order_by(AttackObjectRow.attack_id)
        .options(defer(AttackObjectRow.description))
    )
    named: dict[str, list[AttackObjectRow]] = {}
    for item in items:
        for key in _keys(item) & set(families):
            named.setdefault(key, []).append(item)
    return named


def _keys(item: AttackObjectRow) -> set[str]:
    return {fold(name) for name in (item.name, *item.aliases)}
