"""Vendors and products of exploited vulnerabilities, with their different spellings merged (ADR-025).

Every spelling stays an entity of its own, and links go to the spelling that a source used. A merge is a
separate row. When it ends, everything is as it was before.
"""

from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime

from sqlalchemy import insert, select, update
from sqlalchemy.dialects.postgresql import insert as upsert
from sqlalchemy.orm import Session

from sentinel.intelligence.domain import CVE_LIST_SOURCE_ID, KEV_SOURCE_ID
from sentinel.intelligence.models import (
    AffectedEntityRow,
    CveRecordRow,
    EntityMergeRow,
    KevEntryRow,
    ProductRow,
)
from sentinel.intelligence.name_decisions import SAME_VENDORS, SEPARATE
from sentinel.intelligence.naming import (
    Merge,
    MergeMethod,
    Name,
    SameVendor,
    Separate,
    merge_products,
    merge_vendors,
    names_nothing,
)
from sentinel.platform.db import SessionFactory
from sentinel.provenance.models import Entity

VENDOR = "vendor"
PRODUCT = "product"

# A CVE, a source and the entity of the vendor or product that it names.
type _Link = tuple[str, str, int]


@dataclass(frozen=True, slots=True)
class _Statement:
    """A source says that a CVE affects a vendor's product. None if it names the vendor alone."""

    cve_id: str
    source_id: str
    vendor: str
    product: str | None


def refresh_affected(
    sessions: SessionFactory,
    same: Sequence[SameVendor] = SAME_VENDORS,
    separate: Sequence[Separate] = SEPARATE,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> None:
    """Read again what each exploited CVE affects, and which names mean the same."""
    now = clock()
    with sessions.begin() as session:
        statements = set(_statements(session))
        vendor_ids = _store_vendors(session, {item.vendor for item in statements})
        product_ids = _store_products(session, statements, vendor_ids)
        links = {
            (
                item.cve_id,
                item.source_id,
                product_ids[item.vendor, item.product] if item.product else vendor_ids[item.vendor],
            )
            for item in statements
        }
        _store_links(session, links, now)

        current = {
            row.entity_id: row
            for row in session.scalars(select(EntityMergeRow).where(EntityMergeRow.ended_at.is_(None)))
        }
        into = {row.entity_id: row.into_id for row in current.values()}
        vendor_merges = merge_vendors(_vendor_names(statements, vendor_ids), same, separate, into)
        shown = {merge.entity_id: merge.into_id for merge in vendor_merges}
        vendor_names: dict[int, list[str]] = defaultdict(list)
        for name, vendor_id in vendor_ids.items():
            vendor_names[shown.get(vendor_id, vendor_id)].append(name)
        products: dict[int, list[Name]] = defaultdict(list)
        for vendor, product in _product_names(statements, product_ids):
            vendor_id = vendor_ids[vendor]
            products[shown.get(vendor_id, vendor_id)].append(product)
        product_merges = merge_products(products, vendor_names, separate, into)
        _store_merges(session, current, [*vendor_merges, *product_merges], now)


def _statements(session: Session) -> Iterator[_Statement]:
    rows = session.execute(
        select(KevEntryRow.cve_id, KevEntryRow.vendor, KevEntryRow.product, CveRecordRow.details)
        .outerjoin(CveRecordRow, KevEntryRow.cve_id == CveRecordRow.cve_id.collate("C"))
        .where(KevEntryRow.removed_at.is_(None))
        .execution_options(yield_per=200)
    )
    for cve_id, vendor, product, details in rows:
        yield from _statement(cve_id, KEV_SOURCE_ID, vendor, product)
        for item in details["affected"] if details else ():
            if _is_affected(
                item["default_status"], [version["status"] for version in item.get("versions", ())]
            ):
                yield from _statement(cve_id, CVE_LIST_SOURCE_ID, item.get("vendor"), item.get("product"))


def _statement(cve_id: str, source_id: str, vendor: str | None, product: str | None) -> Iterator[_Statement]:
    vendor, product = (" ".join((name or "").split()) for name in (vendor, product))
    if not names_nothing(vendor):
        yield _Statement(cve_id, source_id, vendor, None if names_nothing(product) else product)


def _is_affected(default_status: str, statuses: Sequence[str]) -> bool:
    """A record may also list products only to say that they are not affected."""
    if "affected" in statuses or default_status == "affected":
        return True
    return default_status == "unknown" and not statuses


def _store_vendors(session: Session, names: Iterable[str]) -> dict[str, int]:
    """The ID of every vendor ever named, by its spelling."""
    _store_entities(session, VENDOR, names)
    rows = session.execute(select(Entity.key, Entity.id).where(Entity.entity_type == VENDOR))
    return {key: entity_id for key, entity_id in rows}


def _store_products(
    session: Session, statements: Iterable[_Statement], vendor_ids: dict[str, int]
) -> dict[tuple[str, str], int]:
    """The ID of every product ever named, by the spelling of its vendor and its own."""
    named = {(item.vendor, item.product) for item in statements if item.product}
    # No name holds a line break, because _statement() removes them.
    _store_entities(session, PRODUCT, ["\n".join(names) for names in named])
    rows = session.execute(select(Entity.key, Entity.id).where(Entity.entity_type == PRODUCT)).all()
    ids: dict[tuple[str, str], int] = {}
    for key, entity_id in rows:
        vendor, name = key.split("\n")
        ids[vendor, name] = entity_id
    if ids:
        session.execute(
            upsert(ProductRow).on_conflict_do_nothing(),
            [
                {"entity_id": entity_id, "vendor_id": vendor_ids[vendor], "name": name}
                for (vendor, name), entity_id in ids.items()
            ],
        )
    return ids


def _store_entities(session: Session, entity_type: str, keys: Iterable[str]) -> None:
    known = set(session.scalars(select(Entity.key).where(Entity.entity_type == entity_type)))
    new = [{"entity_type": entity_type, "key": key} for key in sorted(set(keys) - known)]
    if new:
        session.execute(insert(Entity), new)


def _vendor_names(statements: Iterable[_Statement], ids: dict[str, int]) -> list[Name]:
    uses = Counter(vendor for vendor, _ in {(item.vendor, item.cve_id) for item in statements})
    in_kev = {item.vendor for item in statements if item.source_id == KEV_SOURCE_ID}
    return [Name(entity_id, name, name in in_kev, uses[name]) for name, entity_id in ids.items()]


def _product_names(
    statements: Iterable[_Statement], ids: dict[tuple[str, str], int]
) -> Iterator[tuple[str, Name]]:
    uses = Counter(key for key, _ in {((item.vendor, item.product), item.cve_id) for item in statements})
    in_kev = {(item.vendor, item.product) for item in statements if item.source_id == KEV_SOURCE_ID}
    for key, entity_id in ids.items():
        yield key[0], Name(entity_id, key[1], key in in_kev, uses[key])


def _store_links(session: Session, links: set[_Link], now: datetime) -> None:
    """Withdraw each link that its source no longer states, and add the new ones."""
    rows = session.execute(
        select(AffectedEntityRow, CveRecordRow.details.is_(None))
        .outerjoin(CveRecordRow, AffectedEntityRow.cve_id == CveRecordRow.cve_id.collate("C"))
        .where(AffectedEntityRow.known_at(None))
    )
    known, withdrawn = set(), []
    for row, unread in rows:
        link = (row.cve_id, row.source_id, row.entity_id)
        # Without the record, as after a restored backup, nobody knows whether it still says so.
        if link in links or (unread and row.source_id == CVE_LIST_SOURCE_ID):
            known.add(link)
        else:
            withdrawn.append(row.id)
    if withdrawn:
        session.execute(
            update(AffectedEntityRow).where(AffectedEntityRow.id.in_(withdrawn)).values(withdrawn_at=now)
        )
    new = [
        {"cve_id": cve_id, "source_id": source_id, "entity_id": entity_id, "observed_at": now}
        for cve_id, source_id, entity_id in links - known
    ]
    if new:
        session.execute(insert(AffectedEntityRow), new)


def _store_merges(
    session: Session, current: dict[int, EntityMergeRow], merges: Sequence[Merge], now: datetime
) -> None:
    """End each merge that no longer holds, and add the new ones."""
    wanted = {merge.entity_id: merge for merge in merges}
    unchanged = {
        entity_id
        for entity_id, row in current.items()
        if wanted.get(entity_id)
        == Merge(row.entity_id, row.into_id, MergeMethod(row.method), row.reason, row.source_url)
    }
    ended = [row.id for entity_id, row in current.items() if entity_id not in unchanged]
    if ended:
        session.execute(update(EntityMergeRow).where(EntityMergeRow.id.in_(ended)).values(ended_at=now))
    new = [asdict(merge) | {"merged_at": now} for merge in merges if merge.entity_id not in unchanged]
    if new:
        session.execute(insert(EntityMergeRow), new)
