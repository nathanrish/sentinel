"""Read access to vendors, their products and the exploited CVEs that affect them (ADR-025)."""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import ColumnElement, Select, case, func, select
from sqlalchemy.orm import Session, aliased

from sentinel.intelligence.domain import KEV_SOURCE_ID
from sentinel.intelligence.entity_resolution import VENDOR
from sentinel.intelligence.models import AffectedEntityRow, EntityMergeRow, KevEntryRow, ProductRow
from sentinel.provenance.models import Entity, Source


@dataclass(frozen=True, slots=True)
class NamedEntity:
    id: int
    name: str


@dataclass(frozen=True, slots=True)
class CountedEntity:
    id: int
    name: str
    # Exploited CVEs that any source links to it, and those that CISA lists under it.
    cve_count: int
    kev_count: int


@dataclass(frozen=True, slots=True)
class Affected:
    cve_id: str
    vendor: NamedEntity
    # None if the source names the vendor alone.
    product: NamedEntity | None
    # What the source wrote.
    vendor_spelling: str
    product_spelling: str | None
    source_id: str
    source_name: str
    observed_at: datetime


def _counts(cve_id: ColumnElement[str], source_id: ColumnElement[str]) -> tuple[ColumnElement[int], ...]:
    return (
        func.count(cve_id.distinct()),
        func.count(case((source_id == KEV_SOURCE_ID, cve_id)).distinct()),
    )


def _links(moment: datetime | None = None) -> Select[str, str, int, int, int | None, str | None, datetime]:
    """Each statement of a source, as known at the moment or now, with the names that are shown."""
    product, vendor_merge, product_merge = ProductRow, aliased(EntityMergeRow), aliased(EntityMergeRow)
    vendor_id = func.coalesce(product.vendor_id, AffectedEntityRow.entity_id)
    return (
        select(
            AffectedEntityRow.cve_id,
            AffectedEntityRow.source_id,
            vendor_id.label("spelling_id"),
            func.coalesce(vendor_merge.into_id, vendor_id).label("vendor_id"),
            func.coalesce(product_merge.into_id, product.entity_id).label("product_id"),
            product.name.label("product_spelling"),
            AffectedEntityRow.observed_at,
        )
        .where(AffectedEntityRow.known_at(moment))
        .outerjoin(product, product.entity_id == AffectedEntityRow.entity_id)
        .outerjoin(vendor_merge, (vendor_merge.entity_id == vendor_id) & vendor_merge.ended_at.is_(None))
        .outerjoin(
            product_merge,
            (product_merge.entity_id == product.entity_id) & product_merge.ended_at.is_(None),
        )
    )


def list_vendors(
    session: Session, search: str | None, *, limit: int, offset: int
) -> tuple[list[CountedEntity], int]:
    """The vendors with exploited CVEs, those that CISA lists most often first."""
    links = _links().subquery()
    cves, kev = _counts(links.c.cve_id, links.c.source_id)
    query = (
        select(Entity.id, Entity.key, cves, kev)
        .join(links, links.c.vendor_id == Entity.id)
        .group_by(Entity.id, Entity.key)
    )
    if search:
        spelling = aliased(Entity)
        named = (
            select(links.c.vendor_id)
            .join(spelling, spelling.id == links.c.spelling_id)
            .where(spelling.key.icontains(search, autoescape=True))
        )
        query = query.where(Entity.id.in_(named))
    total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = session.execute(query.order_by(kev.desc(), cves.desc(), Entity.key).limit(limit).offset(offset))
    return [CountedEntity(*row) for row in rows], total


def get_vendor(session: Session, vendor_id: int) -> NamedEntity | None:
    """The vendor as it is shown, also when the ID belongs to another of its spellings."""
    shown = select(EntityMergeRow.into_id).where(
        EntityMergeRow.entity_id == vendor_id, EntityMergeRow.ended_at.is_(None)
    )
    query = select(Entity.id, Entity.key).where(
        Entity.id == func.coalesce(shown.scalar_subquery(), vendor_id), Entity.entity_type == VENDOR
    )
    row = session.execute(query).first()
    return NamedEntity(*row) if row else None


def get_product(session: Session, product_id: int) -> tuple[NamedEntity, NamedEntity] | None:
    """The product as it is shown, and its vendor."""
    merge = select(EntityMergeRow.into_id).where(
        EntityMergeRow.entity_id == product_id, EntityMergeRow.ended_at.is_(None)
    )
    row = session.get(ProductRow, session.scalar(merge) or product_id)
    vendor = get_vendor(session, row.vendor_id) if row else None
    return (NamedEntity(row.entity_id, row.name), vendor) if row and vendor else None


def list_spellings(session: Session, vendor_id: int) -> Sequence[tuple[str, EntityMergeRow]]:
    """The other names of a vendor, each with the reason why it is shown as this one."""
    rows = session.execute(
        select(Entity.key, EntityMergeRow)
        .join(EntityMergeRow, EntityMergeRow.entity_id == Entity.id)
        .where(EntityMergeRow.into_id == vendor_id, EntityMergeRow.ended_at.is_(None))
        .order_by(Entity.key)
    )
    return [(name, merge) for name, merge in rows]


def list_products(session: Session, vendor_id: int, moment: datetime | None = None) -> list[CountedEntity]:
    links = _links(moment).subquery()
    cves, kev = _counts(links.c.cve_id, links.c.source_id)
    rows = session.execute(
        select(ProductRow.entity_id, ProductRow.name, cves, kev)
        .join(links, links.c.product_id == ProductRow.entity_id)
        .where(links.c.vendor_id == vendor_id)
        .group_by(ProductRow.entity_id)
        .order_by(kev.desc(), cves.desc(), ProductRow.name)
    )
    return [CountedEntity(*row) for row in rows]


def list_vulnerabilities(
    session: Session,
    vendor_id: int,
    product_id: int | None,
    moment: datetime | None = None,
    *,
    limit: int,
    offset: int,
) -> tuple[Sequence[KevEntryRow], int]:
    """The exploited CVEs that a source links to the vendor, newest listing first."""
    links = _links(moment).subquery()
    named = select(links.c.cve_id).where(links.c.vendor_id == vendor_id)
    if product_id is not None:
        named = named.where(links.c.product_id == product_id)
    query = select(KevEntryRow).where(KevEntryRow.cve_id.in_(named))
    total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
    ordered = query.order_by(KevEntryRow.date_added.desc(), KevEntryRow.cve_id.desc())
    return session.scalars(ordered.limit(limit).offset(offset)).all(), total


def list_affected(
    session: Session, cve_ids: Collection[str], moment: datetime | None = None
) -> list[Affected]:
    """What each source says that exploited CVEs affect."""
    links = _links(moment).where(AffectedEntityRow.cve_id.in_(cve_ids)).subquery()
    vendor, spelling, product = aliased(Entity), aliased(Entity), aliased(ProductRow)
    rows = session.execute(
        select(
            links.c.cve_id,
            vendor.id,
            vendor.key,
            product.entity_id,
            product.name,
            spelling.key,
            links.c.product_spelling,
            Source,
            links.c.observed_at,
        )
        .select_from(links)
        .join(vendor, vendor.id == links.c.vendor_id)
        .join(spelling, spelling.id == links.c.spelling_id)
        .outerjoin(product, product.entity_id == links.c.product_id)
        .join(Source, Source.id == links.c.source_id)
        .order_by(links.c.source_id, vendor.key, product.name, spelling.key, links.c.product_spelling)
    )
    return [
        Affected(
            cve_id=cve_id,
            vendor=NamedEntity(vendor_id, vendor_name),
            product=None if product_id is None else NamedEntity(product_id, product_name),
            vendor_spelling=vendor_spelling,
            product_spelling=product_spelling,
            source_id=source.id,
            source_name=source.name,
            observed_at=observed_at,
        )
        for (
            cve_id,
            vendor_id,
            vendor_name,
            product_id,
            product_name,
            vendor_spelling,
            product_spelling,
            source,
            observed_at,
        ) in rows
    ]
