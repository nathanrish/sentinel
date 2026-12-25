"""The graph around one vulnerability, vendor, product or ATT&CK object, one step at a time (ADR-026)."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from typing import Literal

from sqlalchemy.orm import Session

from sentinel.intelligence import attack_queries, link_reviews, technique_claims, vendors
from sentinel.intelligence.domain import KEV_SOURCE_ID, AttackKind
from sentinel.intelligence.link_reviews import LinkId, Review
from sentinel.intelligence.models import AttackObjectRow, AttackReleaseRow, KevEntryRow
from sentinel.intelligence.queries import get_vulnerability
from sentinel.intelligence.technique_claims import Claim
from sentinel.intelligence.vendors import Affected
from sentinel.provenance.domain import Classification


class NodeType(StrEnum):
    VULNERABILITY = "vulnerability"
    VENDOR = "vendor"
    PRODUCT = "product"
    TECHNIQUE = "technique"
    GROUP = "group"
    SOFTWARE = "software"
    CAMPAIGN = "campaign"
    MITIGATION = "mitigation"


class Relation(StrEnum):
    # From a vulnerability to a vendor or product.
    AFFECTS = "affects"
    # From a vulnerability to a technique.
    EXPLOITATION = "exploitation_technique"
    PRIMARY_IMPACT = "primary_impact"
    SECONDARY_IMPACT = "secondary_impact"
    # Between ATT&CK objects.
    USES = "uses"
    MITIGATES = "mitigates"
    ATTRIBUTED_TO = "attributed-to"
    # From a product to its vendor.
    MADE_BY = "made_by"


@dataclass(frozen=True, slots=True)
class Node:
    type: NodeType
    # A CVE ID, an ATT&CK ID, or the number of a vendor or product.
    key: str
    name: str


@dataclass(frozen=True, slots=True)
class Report:
    name: str
    url: str


@dataclass(frozen=True, slots=True)
class Statement:
    """One source's word for a link."""

    source_name: str
    classification: Classification
    # In the source's words.
    text: str
    evidence: tuple[Report, ...]
    # When SENTINEL first found it. The source may have stated it earlier.
    known_since: datetime


@dataclass(frozen=True, slots=True)
class Link:
    relation: Relation
    # Outgoing when the link starts at the node that was asked for.
    direction: Literal["outgoing", "incoming"]
    node: Node
    statements: tuple[Statement, ...]
    reviews: tuple[Review, ...] = ()


@dataclass(frozen=True, slots=True)
class Section:
    """The neighbours of one type."""

    type: NodeType
    links: Sequence[Link]
    # How many links there are. More than are listed when the list was cut.
    total: int


@dataclass(frozen=True, slots=True)
class Neighbourhood:
    node: Node
    sections: Sequence[Section]


# Longer numbers do not fit the database's type.
_MAX_DIGITS = 18
# More than any node has.
_ALL_LINKS = 100_000
_ATTACK_TYPES = {NodeType(kind): kind for kind in AttackKind if kind is not AttackKind.TACTIC}


def neighbours(
    session: Session, node_type: NodeType, key: str, limit: int, moment: datetime | None = None
) -> Neighbourhood | None:
    """The node and at most `limit` links to each type of node, as known at the moment, or now.

    None if there is no such node. Names are always today's.
    """
    found = _neighbours(session, node_type, key, limit, moment)
    if found is None:
        return None
    reviews = link_reviews.list_for_node(session, found.node.type, found.node.key, moment)
    if not reviews:
        return found
    sections = [
        replace(
            section,
            links=[
                replace(link, reviews=tuple(reviews.get(link_id(found.node, link), ())))
                for link in section.links
            ],
        )
        for section in found.sections
    ]
    return replace(found, sections=sections)


def link_id(node: Node, link: Link) -> LinkId:
    start, end = (node, link.node) if link.direction == "outgoing" else (link.node, node)
    return LinkId(link.relation, start.type, start.key, end.type, end.key)


def find_link(
    session: Session, start: tuple[NodeType, str], relation: Relation, end: tuple[NodeType, str]
) -> LinkId | None:
    """The link as it stands now, with its ends under their present keys. None if no source states it."""
    # The end may be another name of a vendor or product, so it is looked up as well.
    target = _neighbours(session, *end, 1, None)
    found = _neighbours(session, *start, _ALL_LINKS, None)
    if target is None or found is None:
        return None
    links = (link for section in found.sections for link in section.links)
    return next(
        (
            link_id(found.node, link)
            for link in links
            if link.direction == "outgoing"
            and link.relation == relation
            and (link.node.type, link.node.key) == (target.node.type, target.node.key)
        ),
        None,
    )


def _neighbours(
    session: Session, node_type: NodeType, key: str, limit: int, moment: datetime | None
) -> Neighbourhood | None:
    releases = attack_queries.list_releases(session)
    release = next((item for item in releases if moment is None or item.retrieved_at <= moment), None)
    if node_type is NodeType.VULNERABILITY:
        return _of_vulnerability(session, release, key, limit, moment)
    if node_type in _ATTACK_TYPES:
        item = attack_queries.get_object(session, release, _ATTACK_TYPES[node_type], key) if release else None
        return _of_attack_object(session, release, item, limit, moment) if release and item else None
    number = int(key) if key.isdecimal() and len(key) <= _MAX_DIGITS else 0
    if node_type is NodeType.VENDOR:
        return _of_vendor(session, number, limit, moment)
    return _of_product(session, number, limit, moment)


def _of_vulnerability(
    session: Session, release: AttackReleaseRow | None, cve_id: str, limit: int, moment: datetime | None
) -> Neighbourhood | None:
    found = get_vulnerability(session, cve_id)
    if found is None:
        return None
    named = found.kev or found.record
    node = Node(NodeType.VULNERABILITY, cve_id, named.name if named else cve_id)
    affected = vendors.list_affected(session, [cve_id], moment)
    products = _by_node((_product(item), _affects(item)) for item in affected if item.product)
    makers = _by_node((_vendor(item), _affects(item)) for item in affected)
    claims = [
        Link(Relation(claim.row.type), "outgoing", _technique(claim), (_claimed(claim),))
        for claim in technique_claims.list_for_cve(session, release, cve_id, moment)
    ]
    return Neighbourhood(
        node,
        [
            _cut(NodeType.PRODUCT, _links(Relation.AFFECTS, "outgoing", products), limit),
            _cut(NodeType.VENDOR, _links(Relation.AFFECTS, "outgoing", makers), limit),
            _cut(NodeType.TECHNIQUE, claims, limit),
        ],
    )


def _of_vendor(session: Session, vendor_id: int, limit: int, moment: datetime | None) -> Neighbourhood | None:
    vendor = vendors.get_vendor(session, vendor_id)
    if vendor is None:
        return None
    products = vendors.list_products(session, vendor.id, moment)
    links = [
        Link(Relation.MADE_BY, "incoming", Node(NodeType.PRODUCT, str(item.id), item.name), ())
        for item in products[:limit]
    ]
    return Neighbourhood(
        Node(NodeType.VENDOR, str(vendor.id), vendor.name),
        [
            _vulnerabilities(session, vendor.id, None, limit, moment),
            Section(NodeType.PRODUCT, links, len(products)),
        ],
    )


def _of_product(
    session: Session, product_id: int, limit: int, moment: datetime | None
) -> Neighbourhood | None:
    found = vendors.get_product(session, product_id)
    if found is None:
        return None
    product, vendor = found
    maker = Link(Relation.MADE_BY, "outgoing", Node(NodeType.VENDOR, str(vendor.id), vendor.name), ())
    return Neighbourhood(
        Node(NodeType.PRODUCT, str(product.id), product.name),
        [
            _vulnerabilities(session, vendor.id, product.id, limit, moment),
            Section(NodeType.VENDOR, [maker], 1),
        ],
    )


def _vulnerabilities(
    session: Session, vendor_id: int, product_id: int | None, limit: int, moment: datetime | None
) -> Section:
    rows, total = vendors.list_vulnerabilities(session, vendor_id, product_id, moment, limit=limit, offset=0)
    stated: dict[str, list[Statement]] = {row.cve_id: [] for row in rows}
    for item in vendors.list_affected(session, list(stated), moment):
        same_product = product_id is None or (item.product is not None and item.product.id == product_id)
        if item.vendor.id == vendor_id and same_product:
            stated[item.cve_id].append(_affects(item))
    return Section(
        NodeType.VULNERABILITY,
        [
            Link(Relation.AFFECTS, "incoming", _vulnerability(row), tuple(dict.fromkeys(stated[row.cve_id])))
            for row in rows
        ],
        total,
    )


def _of_attack_object(
    session: Session,
    release: AttackReleaseRow,
    item: AttackObjectRow,
    limit: int,
    moment: datetime | None,
) -> Neighbourhood:
    loaded = {item.number: item.retrieved_at for item in attack_queries.list_releases(session)}
    counts = attack_queries.count_related(session, release, item)
    sections = []
    for node_type, kind in _ATTACK_TYPES.items():
        if kind not in counts:
            continue
        rows = attack_queries.list_related(session, release, item, kind, limit=limit, offset=0)
        ids = {reference for row in rows for reference in row.relationship.reference_ids}
        known = attack_queries.references(session, ids)
        links = [
            Link(
                Relation(row.relationship.type),
                "outgoing" if row.outgoing else "incoming",
                Node(node_type, row.other.attack_id, row.other.name),
                (
                    Statement(
                        row.source.name,
                        Classification(row.relationship.classification),
                        row.relationship.description,
                        tuple(
                            Report(known[number].name, known[number].url)
                            for number in row.relationship.reference_ids
                        ),
                        loaded[row.relationship.first_release],
                    ),
                ),
            )
            for row in rows
        ]
        sections.append(Section(node_type, links, counts[kind]))
    if item.kind == AttackKind.TECHNIQUE:
        claims, total = technique_claims.list_for_technique(
            session, release, item, moment, limit=limit, offset=0
        )
        links = [
            Link(
                Relation(claim.row.type),
                "incoming",
                Node(NodeType.VULNERABILITY, claim.row.cve_id, claim.cve_name or claim.row.cve_id),
                (_claimed(claim),),
            )
            for claim in claims
        ]
        sections.insert(0, Section(NodeType.VULNERABILITY, links, total))
    return Neighbourhood(Node(NodeType(item.kind), item.attack_id, item.name), sections)


def _by_node(pairs: Iterable[tuple[Node, Statement]]) -> dict[Node, dict[Statement, None]]:
    """Several sources, or several of their words, may lead to one node."""
    found: dict[Node, dict[Statement, None]] = {}
    for node, statement in pairs:
        found.setdefault(node, {})[statement] = None
    return found


def _links(
    relation: Relation, direction: Literal["outgoing", "incoming"], nodes: dict[Node, dict[Statement, None]]
) -> list[Link]:
    return [Link(relation, direction, node, tuple(statements)) for node, statements in nodes.items()]


def _cut(node_type: NodeType, links: Sequence[Link], limit: int) -> Section:
    return Section(node_type, links[:limit], len(links))


def _vulnerability(row: KevEntryRow) -> Node:
    return Node(NodeType.VULNERABILITY, row.cve_id, row.name)


def _vendor(item: Affected) -> Node:
    return Node(NodeType.VENDOR, str(item.vendor.id), item.vendor.name)


def _product(item: Affected) -> Node:
    if item.product is None:
        raise ValueError("the source names no product")
    return Node(NodeType.PRODUCT, str(item.product.id), item.product.name)


def _technique(claim: Claim) -> Node:
    """The technique that is valid now, if MITRE replaced the one that the source names."""
    current = claim.replaced_by or claim.technique
    if current is None:
        return Node(NodeType.TECHNIQUE, claim.row.technique_id, claim.row.technique_id)
    return Node(NodeType.TECHNIQUE, current.attack_id, current.name)


def _affects(item: Affected) -> Statement:
    if item.source_id == KEV_SOURCE_ID:
        url = f"https://www.cisa.gov/known-exploited-vulnerabilities-catalog?field_cve={item.cve_id}"
    else:
        url = f"https://www.cve.org/CVERecord?id={item.cve_id}"
    text = " ".join(filter(None, (item.vendor_spelling, item.product_spelling)))
    return Statement(
        item.source_name,
        Classification.SOURCE_CLAIM,
        text,
        (Report(item.source_name, url),),
        item.observed_at,
    )


def _claimed(claim: Claim) -> Statement:
    row = claim.row
    return Statement(
        claim.source.name,
        Classification(row.classification),
        row.comment,
        tuple(Report(url.split("/")[2], url) for url in row.report_urls),
        row.observed_at,
    )
