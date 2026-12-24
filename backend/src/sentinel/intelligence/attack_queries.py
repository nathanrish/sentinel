"""Read access to ATT&CK, always for one release."""

from collections.abc import Collection
from dataclasses import dataclass

from sqlalchemy import ColumnElement, Select, String, case, func, or_, select
from sqlalchemy.orm import Session, aliased, defer

from sentinel.intelligence.domain import AttackKind, AttackRelationshipType
from sentinel.intelligence.models import (
    AttackObjectRow,
    AttackReferenceRow,
    AttackRelationshipRow,
    AttackReleaseRow,
)
from sentinel.provenance.models import Source

_LINK = AttackRelationshipRow


@dataclass(frozen=True, slots=True)
class AttackFilter:
    kind: AttackKind
    search: str | None = None
    # The ATT&CK ID of a tactic.
    tactic: str | None = None
    # Also what MITRE revoked or deprecated.
    include_retired: bool = False


@dataclass(frozen=True, slots=True)
class RelatedObject:
    """A relationship as seen from one of its two objects."""

    relationship: AttackRelationshipRow
    other: AttackObjectRow
    # True when the relationship starts at the object it was looked up from.
    outgoing: bool
    source: Source


@dataclass(frozen=True, slots=True)
class TechniqueUse:
    attack_id: str
    name: str
    tactics: list[str]
    groups: int


def list_releases(session: Session) -> list[AttackReleaseRow]:
    return list(session.scalars(select(AttackReleaseRow).order_by(AttackReleaseRow.number.desc())))


def list_objects(
    session: Session, release: AttackReleaseRow, criteria: AttackFilter, limit: int, offset: int
) -> tuple[list[AttackObjectRow], int]:
    conditions = [AttackObjectRow.in_release(release.number), AttackObjectRow.kind == criteria.kind]
    if not criteria.include_retired:
        conditions += [AttackObjectRow.revoked.is_(False), AttackObjectRow.deprecated.is_(False)]
    if criteria.tactic:
        conditions.append(AttackObjectRow.tactics.contains([criteria.tactic]))
    if criteria.search:
        columns = (
            AttackObjectRow.attack_id,
            AttackObjectRow.name,
            func.array_to_string(AttackObjectRow.aliases, "\n", type_=String),
        )
        conditions.append(or_(*(column.icontains(criteria.search, autoescape=True) for column in columns)))
    total = session.scalar(select(func.count()).select_from(AttackObjectRow).where(*conditions)) or 0
    rows = session.scalars(
        select(AttackObjectRow)
        .where(*conditions)
        .order_by(AttackObjectRow.attack_id)
        .limit(limit)
        .offset(offset)
        .options(defer(AttackObjectRow.description))
    )
    return list(rows), total


def get_object(
    session: Session, release: AttackReleaseRow, kind: AttackKind, attack_id: str
) -> AttackObjectRow | None:
    return session.scalars(
        select(AttackObjectRow).where(
            AttackObjectRow.in_release(release.number),
            AttackObjectRow.kind == kind,
            AttackObjectRow.attack_id == attack_id,
        )
    ).one_or_none()


def list_by_ids(
    session: Session, release: AttackReleaseRow, kind: AttackKind, attack_ids: Collection[str]
) -> list[AttackObjectRow]:
    return _short_list(session, release, kind, AttackObjectRow.attack_id.in_(attack_ids))


def list_techniques(
    session: Session, release: AttackReleaseRow, parent: AttackObjectRow
) -> list[AttackObjectRow]:
    """The techniques of a tactic, or the sub-techniques of a technique."""
    if parent.kind == AttackKind.TACTIC:
        belongs: ColumnElement[bool] = AttackObjectRow.tactics.contains(
            [parent.attack_id]
        ) & AttackObjectRow.parent_id.is_(None)
    elif parent.kind == AttackKind.TECHNIQUE:
        belongs = AttackObjectRow.parent_id == parent.attack_id
    else:
        return []
    current = AttackObjectRow.revoked.is_(False) & AttackObjectRow.deprecated.is_(False)
    return _short_list(session, release, AttackKind.TECHNIQUE, belongs & current)


def list_tactics(session: Session, release: AttackReleaseRow) -> list[AttackObjectRow]:
    current = AttackObjectRow.revoked.is_(False) & AttackObjectRow.deprecated.is_(False)
    return _short_list(session, release, AttackKind.TACTIC, current)


def count_groups_by_technique(session: Session, release: AttackReleaseRow) -> list[TechniqueUse]:
    """Each current technique, and the groups that use it or one of its sub-techniques."""
    used, group = aliased(AttackObjectRow), aliased(AttackObjectRow)
    uses = (
        select(func.coalesce(used.parent_id, used.attack_id).label("attack_id"), group.entity_id)
        .select_from(_LINK)
        .join(used, used.entity_id == _LINK.to_entity_id)
        .join(group, group.entity_id == _LINK.from_entity_id)
        .where(
            _LINK.in_release(release.number),
            _LINK.type == AttackRelationshipType.USES,
            *(item.in_release(release.number) for item in (used, group)),
            *(item.revoked.is_(False) & item.deprecated.is_(False) for item in (used, group)),
            used.kind == AttackKind.TECHNIQUE,
            group.kind == AttackKind.GROUP,
        )
        .subquery()
    )
    rows = session.execute(
        select(
            AttackObjectRow.attack_id,
            AttackObjectRow.name,
            AttackObjectRow.tactics,
            func.count(uses.c.entity_id.distinct()),
        )
        .outerjoin(uses, uses.c.attack_id == AttackObjectRow.attack_id)
        .where(
            AttackObjectRow.in_release(release.number),
            AttackObjectRow.kind == AttackKind.TECHNIQUE,
            AttackObjectRow.parent_id.is_(None),
            AttackObjectRow.revoked.is_(False),
            AttackObjectRow.deprecated.is_(False),
        )
        .group_by(AttackObjectRow.id)
        .order_by(AttackObjectRow.attack_id)
    )
    return [TechniqueUse(*row) for row in rows]


def _short_list(
    session: Session, release: AttackReleaseRow, kind: AttackKind, condition: ColumnElement[bool]
) -> list[AttackObjectRow]:
    rows = session.scalars(
        select(AttackObjectRow)
        .where(AttackObjectRow.in_release(release.number), AttackObjectRow.kind == kind, condition)
        .order_by(AttackObjectRow.attack_id)
        .options(defer(AttackObjectRow.description))
    )
    return list(rows)


def _related[*T](query: Select[*T], release: AttackReleaseRow, item: AttackObjectRow) -> Select[*T]:
    """Join each relationship of the object with the object at its other end."""
    other = case((_LINK.from_entity_id == item.entity_id, _LINK.to_entity_id), else_=_LINK.from_entity_id)
    return query.join(AttackObjectRow, AttackObjectRow.entity_id == other).where(
        or_(_LINK.from_entity_id == item.entity_id, _LINK.to_entity_id == item.entity_id),
        _LINK.in_release(release.number),
        AttackObjectRow.in_release(release.number),
    )


def count_related(session: Session, release: AttackReleaseRow, item: AttackObjectRow) -> dict[str, int]:
    """How many relationships the object has with each kind of object."""
    query = _related(select(AttackObjectRow.kind, func.count()).select_from(_LINK), release, item)
    return {kind: count for kind, count in session.execute(query.group_by(AttackObjectRow.kind))}


def list_related(
    session: Session,
    release: AttackReleaseRow,
    item: AttackObjectRow,
    kind: AttackKind,
    *,
    limit: int,
    offset: int,
) -> list[RelatedObject]:
    query = _related(select(_LINK, AttackObjectRow, Source).select_from(_LINK), release, item)
    rows = session.execute(
        query.join(Source, Source.id == _LINK.source_id)
        .where(AttackObjectRow.kind == kind)
        .order_by(AttackObjectRow.attack_id, _LINK.type, _LINK.id)
        .limit(limit)
        .offset(offset)
        .options(defer(AttackObjectRow.description))
    )
    return [
        RelatedObject(link, other, link.from_entity_id == item.entity_id, source)
        for link, other, source in rows
    ]


def references(session: Session, ids: Collection[int]) -> dict[int, AttackReferenceRow]:
    rows = session.scalars(select(AttackReferenceRow).where(AttackReferenceRow.id.in_(ids)))
    return {row.id: row for row in rows}
