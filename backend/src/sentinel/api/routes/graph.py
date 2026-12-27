"""The graph of vulnerabilities, vendors, products and ATT&CK objects."""

from datetime import UTC, date, datetime, time
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path, Query, Request
from pydantic import BaseModel, ConfigDict, StringConstraints

from sentinel.accounts import service as accounts
from sentinel.accounts.domain import Outcome
from sentinel.api.access import AnalystDep, WriterDep, action_name
from sentinel.api.dependencies import SessionDep
from sentinel.api.errors import Problem
from sentinel.intelligence import graph, link_reviews
from sentinel.intelligence.graph import NodeType, Relation
from sentinel.intelligence.link_reviews import Verdict
from sentinel.provenance.domain import Classification

router = APIRouter(prefix="/graph", tags=["graph"])


class GraphNode(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    type: NodeType
    # A CVE ID, an ATT&CK ID, or the number of a vendor or product. Unique within a type only.
    key: str
    name: str


class GraphReport(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    url: str


class GraphStatement(BaseModel):
    """One source's word for a link."""

    model_config = ConfigDict(from_attributes=True)

    source_name: str
    classification: Classification
    text: str
    evidence: list[GraphReport]
    # When SENTINEL first found it. The source may have stated it earlier.
    known_since: datetime


class GraphReview(BaseModel):
    """An analyst's verdict on a link."""

    model_config = ConfigDict(from_attributes=True)

    verdict: Verdict
    reason: str
    author: str
    at: datetime


class GraphLink(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    relation: Relation
    # Outgoing when the link starts at the node that was asked for.
    direction: Literal["outgoing", "incoming"]
    node: GraphNode
    # Empty only between a product and its vendor. That link comes from how the sources name the product.
    statements: list[GraphStatement]
    # The latest verdict of each analyst, newest first.
    reviews: list[GraphReview]


class GraphSection(BaseModel):
    """The links to nodes of one type."""

    model_config = ConfigDict(from_attributes=True)

    type: NodeType
    links: list[GraphLink]
    total: int
    # True when there are more links than are listed.
    cut: bool


class GraphNeighbours(BaseModel):
    # Differs from what was asked for when that is another name of a vendor or product.
    node: GraphNode
    # The end of the day that was asked for. Null for the current state.
    known_at: datetime | None
    sections: list[GraphSection]


@router.get("/{node_type}/{key}", responses={404: {"model": Problem}})
def get_neighbours(
    session: SessionDep,
    node_type: NodeType,
    key: Annotated[str, Path(max_length=30)],
    limit: Annotated[int, Query(ge=1, le=100, description="Links to list for each type of node")] = 25,
    on: Annotated[
        date | None, Query(description="List what SENTINEL knew at the end of this day, UTC")
    ] = None,
) -> GraphNeighbours:
    """List what is one step away from a node, by type, with what each source says about the link."""
    known_at = datetime.combine(on, time.max, UTC) if on else None
    found = graph.neighbours(session, node_type, key, limit, known_at)
    if found is None:
        raise HTTPException(404, f"SENTINEL has no {node_type} {key}.")
    return GraphNeighbours(
        node=GraphNode.model_validate(found.node),
        known_at=known_at,
        sections=[
            GraphSection(
                type=section.type,
                links=[GraphLink.model_validate(link) for link in section.links],
                total=section.total,
                cut=section.total > len(section.links),
            )
            for section in found.sections
            if section.total
        ],
    )


class LinkEnd(BaseModel):
    type: NodeType
    key: Annotated[str, StringConstraints(max_length=30)]


class NewReview(BaseModel):
    # Where the link starts and ends, not the node from which it was reached.
    start: LinkEnd
    relation: Relation
    end: LinkEnd
    verdict: Verdict
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


@router.post(
    "/reviews",
    status_code=201,
    responses={401: {"model": Problem}, 403: {"model": Problem}, 404: {"model": Problem}},
)
def review_link(review: NewReview, request: Request, member: AnalystDep, writer: WriterDep) -> GraphReview:
    """Say whether a link holds. This replaces your last verdict on the link, which stays on record."""
    link = graph.find_link(
        writer, (review.start.type, review.start.key), review.relation, (review.end.type, review.end.key)
    )
    if link is None:
        raise HTTPException(404, "No source states this link now.")
    now = datetime.now(UTC)
    link_reviews.add(
        writer, link, verdict=review.verdict, reason=review.reason, account_id=member.id, now=now
    )
    accounts.record(
        writer,
        member,
        action_name(request),
        Outcome.DONE,
        target=f"{link.start_key} {link.relation} {link.end_key}: {review.verdict}",
        request_id=request.state.request_id,
        now=now,
    )
    return GraphReview(verdict=review.verdict, reason=review.reason, author=member.name, at=now)
