"""Imported inventories. Only what SENTINEL reads of a bill is kept, and it never changes (ADR-038)."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Annotated, Any, Self

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, Session, mapped_column

from sentinel.accounts.models import Account
from sentinel.platform.db import Base
from sentinel.quantum.inventory import Inventory

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class Authorisation(BaseModel):
    """Who allowed the inventory of this system, and when."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    given_by: Label
    # What was allowed, such as "Inventory of all servers of the web shop".
    scope: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
    given_on: date
    valid_until: date | None = None

    @model_validator(mode="after")
    def _in_order(self) -> Self:
        if self.valid_until is not None and self.valid_until < self.given_on:
            raise ValueError("the authorisation ends before it was given")
        return self

    def covers(self, day: date) -> bool:
        return self.given_on <= day and (self.valid_until is None or day <= self.valid_until)


class InventoryRow(Base):
    __tablename__ = "crypto_inventories"
    __table_args__ = (
        CheckConstraint("name ~ '\\S'", name="name"),
        CheckConstraint("owner ~ '\\S'", name="owner"),
        CheckConstraint("jsonb_typeof(authorisation) = 'object'", name="authorisation"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    name: Mapped[str]
    owner: Mapped[str]
    authorisation: Mapped[dict[str, Any]] = mapped_column(JSONB)
    content: Mapped[dict[str, Any]] = mapped_column(JSONB)
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


@dataclass(frozen=True, slots=True)
class Imported:
    id: uuid.UUID
    name: str
    owner: str
    authorisation: Authorisation
    author: str
    at: datetime
    inventory: Inventory


@dataclass(frozen=True, slots=True)
class Subject:
    """What the inventory is about."""

    name: str
    owner: str
    authorisation: Authorisation


def add(
    session: Session, subject: Subject, inventory: Inventory, *, account_id: uuid.UUID, now: datetime
) -> uuid.UUID:
    inventory_id = uuid.uuid4()
    session.add(
        InventoryRow(
            id=inventory_id,
            name=subject.name,
            owner=subject.owner,
            authorisation=subject.authorisation.model_dump(mode="json"),
            content=inventory.model_dump(mode="json"),
            account_id=account_id,
            at=now,
        )
    )
    return inventory_id


def list_all(session: Session) -> Sequence[Imported]:
    """Every inventory, newest first."""
    query = (
        select(InventoryRow, Account.name)
        .join(Account, Account.id == InventoryRow.account_id)
        .order_by(InventoryRow.at.desc(), InventoryRow.id)
    )
    return [_imported(row, author) for row, author in session.execute(query)]


def find(session: Session, inventory_id: uuid.UUID) -> Imported | None:
    row = session.get(InventoryRow, inventory_id)
    if row is None:
        return None
    return _imported(row, session.get_one(Account, row.account_id).name)


def _imported(row: InventoryRow, author: str) -> Imported:
    return Imported(
        id=row.id,
        name=row.name,
        owner=row.owner,
        authorisation=Authorisation.model_validate(row.authorisation),
        author=author,
        at=row.at,
        inventory=Inventory.model_validate(row.content),
    )
