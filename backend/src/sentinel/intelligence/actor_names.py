"""Who says which names belong to an ATT&CK group. Sources disagree, and no side is taken (ADR-027)."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session, defer

from sentinel.intelligence.domain import ATTACK_SOURCE_ID, AttackKind
from sentinel.intelligence.models import ActorRecordRow, AttackObjectRow, AttackReleaseRow
from sentinel.intelligence.naming import fold
from sentinel.provenance.models import Source


@dataclass(frozen=True, slots=True)
class NameClaim:
    """A source's statement that a name belongs to one of its entries."""

    source_name: str
    # The main name of that entry, which may be another group than the one asked about.
    holder: str
    # The ATT&CK ID of the entry, if it is ATT&CK's.
    attack_id: str | None


@dataclass(frozen=True, slots=True)
class ClaimedName:
    name: str
    claims: Sequence[NameClaim]


@dataclass(frozen=True, slots=True)
class OverlappingRecord:
    """An entry of another source that shares a name with the group."""

    row: ActorRecordRow
    source: Source
    shared_names: Sequence[str]
    # Every ATT&CK group that shares a name with the entry, the one asked about included.
    groups: Sequence[AttackObjectRow]


@dataclass(frozen=True, slots=True)
class GroupNames:
    names: Sequence[ClaimedName]
    records: Sequence[OverlappingRecord]


def names_of_group(session: Session, release: AttackReleaseRow, group: AttackObjectRow) -> GroupNames:
    """The names that ATT&CK gives a group, and what other sources say about the same names."""
    own = {fold(name): name for name in reversed(_names(group))}
    groups = session.scalars(
        select(AttackObjectRow)
        .where(
            AttackObjectRow.in_release(release.number),
            AttackObjectRow.kind == AttackKind.GROUP,
            AttackObjectRow.revoked.is_(False),
            AttackObjectRow.deprecated.is_(False),
        )
        .order_by(AttackObjectRow.attack_id)
        .options(defer(AttackObjectRow.description))
    ).all()
    # MISP also lists ATT&CK's IDs among an actor's names.
    keys = {item.attack_id: {*map(fold, _names(item)), fold(item.attack_id)} for item in (*groups, group)}
    records = session.execute(
        select(ActorRecordRow, Source)
        .join(Source, Source.id == ActorRecordRow.source_id)
        .where(ActorRecordRow.known_at(None), ActorRecordRow.name_keys.overlap(keys[group.attack_id]))
        .order_by(ActorRecordRow.source_id, ActorRecordRow.name)
    ).all()
    attack_name = session.get_one(Source, ATTACK_SOURCE_ID).name

    names = []
    for key, name in own.items():
        claims = [NameClaim(attack_name, group.name, group.attack_id)]
        claims += [
            NameClaim(attack_name, other.name, other.attack_id)
            for other in groups
            if other.attack_id != group.attack_id and key in keys[other.attack_id]
        ]
        claims += [NameClaim(source.name, row.name, None) for row, source in records if key in row.name_keys]
        names.append(ClaimedName(name, claims))
    return GroupNames(
        names=sorted(names, key=lambda item: (item.name != group.name, item.name.casefold())),
        records=[
            OverlappingRecord(
                row=row,
                source=source,
                shared_names=_shared((row.name, *row.aliases), keys[group.attack_id]),
                groups=[item for item in groups if keys[item.attack_id] & set(row.name_keys)],
            )
            for row, source in records
        ],
    )


def _names(item: AttackObjectRow) -> list[str]:
    return list(dict.fromkeys((item.name, *item.aliases)))


def _shared(names: Iterable[str], keys: set[str]) -> list[str]:
    """Each shared name once, however often it is spelt differently."""
    found: dict[str, str] = {}
    for name in names:
        if fold(name) in keys:
            found.setdefault(fold(name), name)
    return list(found.values())
