"""The graph of vulnerabilities, vendors, products and ATT&CK objects."""

from datetime import UTC, date, datetime, time
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path, Query
from pydantic import BaseModel, ConfigDict

from sentinel.api.dependencies import SessionDep
from sentinel.api.errors import Problem
from sentinel.intelligence import graph
from sentinel.intelligence.graph import NodeType, Relation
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


class GraphLink(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    relation: Relation
    # Outgoing when the link starts at the node that was asked for.
    direction: Literal["outgoing", "incoming"]
    node: GraphNode
    # Empty only between a product and its vendor. That link comes from how the sources name the product.
    statements: list[GraphStatement]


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
