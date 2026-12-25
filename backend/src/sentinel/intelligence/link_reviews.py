"""What analysts think of a link. The sources' own statements stay as they are (ADR-029)."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Identity, Index, and_, or_, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Mapped, Session, mapped_column

from sentinel.accounts.models import Account
from sentinel.platform.db import Base


class Verdict(StrEnum):
    SUPPORTED = "supported"
    DISPUTED = "disputed"
    # Takes back the analyst's earlier verdict.
    WITHDRAWN = "withdrawn"


@dataclass(frozen=True, slots=True)
class LinkId:
    """A link from its start to its end, whichever of the two was asked for."""

    relation: str
    start_type: str
    start_key: str
    end_type: str
    end_key: str


@dataclass(frozen=True, slots=True)
class Review:
    verdict: Verdict
    reason: str
    author: str
    at: datetime


class LinkReviewRow(Base):
    """One verdict. Append-only: a newer one by the same analyst takes the place of the last."""

    __tablename__ = "link_reviews"
    __table_args__ = (
        CheckConstraint("verdict IN ('supported', 'disputed', 'withdrawn')", name="verdict"),
        CheckConstraint("reason ~ '\\S'", name="reason"),
        Index(None, "start_type", "start_key"),
        Index(None, "end_type", "end_key"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    relation: Mapped[str]
    start_type: Mapped[str]
    start_key: Mapped[str]
    end_type: Mapped[str]
    end_key: Mapped[str]
    verdict: Mapped[str]
    reason: Mapped[str]
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


def add(
    session: Session, link: LinkId, *, verdict: Verdict, reason: str, account_id: uuid.UUID, now: datetime
) -> None:
    session.add(
        LinkReviewRow(
            relation=link.relation,
            start_type=link.start_type,
            start_key=link.start_key,
            end_type=link.end_type,
            end_key=link.end_key,
            verdict=verdict,
            reason=reason,
            account_id=account_id,
            at=now,
        )
    )


def list_for_node(
    session: Session, node_type: str, key: str, moment: datetime | None
) -> dict[LinkId, Sequence[Review]]:
    """The verdict of each analyst that stood at the moment, or now, newest first."""
    row = LinkReviewRow
    author = (row.relation, row.start_type, row.start_key, row.end_type, row.end_key, row.account_id)
    query = (
        select(row, Account.name)
        .join(Account, Account.id == row.account_id)
        .where(
            or_(
                and_(row.start_type == node_type, row.start_key == key),
                and_(row.end_type == node_type, row.end_key == key),
            )
        )
        .ext(distinct_on(*author))
        .order_by(*author, row.id.desc())
    )
    if moment is not None:
        query = query.where(row.at <= moment)
    standing = [(item, name) for item, name in session.execute(query) if item.verdict != Verdict.WITHDRAWN]
    found: dict[LinkId, list[Review]] = {}
    for item, name in sorted(standing, key=lambda pair: pair[0].id, reverse=True):
        link = LinkId(item.relation, item.start_type, item.start_key, item.end_type, item.end_key)
        found.setdefault(link, []).append(Review(Verdict(item.verdict), item.reason, name, item.at))
    return dict(found)
