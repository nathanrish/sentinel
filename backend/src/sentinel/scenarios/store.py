"""Saved scenarios. A version is never changed: a new one takes its place (ADR-034)."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, select
from sqlalchemy.dialects.postgresql import JSONB, distinct_on, insert
from sqlalchemy.orm import Mapped, Session, mapped_column

from sentinel.accounts.models import Account
from sentinel.platform.db import Base
from sentinel.scenarios.domain import Scenario


class ConflictError(Exception):
    """The version cannot be saved. The message is safe to show to users."""


class ScenarioVersionRow(Base):
    __tablename__ = "scenario_versions"
    __table_args__ = (
        CheckConstraint("version >= 1", name="version"),
        CheckConstraint("reason ~ '\\S'", name="reason"),
    )

    scenario_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    version: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    content: Mapped[dict[str, Any]] = mapped_column(JSONB)
    # Why this version was made.
    reason: Mapped[str]
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


@dataclass(frozen=True, slots=True)
class Saved:
    id: uuid.UUID
    version: int
    reason: str
    author: str
    at: datetime
    scenario: Scenario


def save(
    session: Session, scenario: Scenario, *, reason: str, account_id: uuid.UUID, now: datetime
) -> tuple[uuid.UUID, int]:
    """Store the first version of a new scenario."""
    scenario_id = uuid.uuid4()
    _insert(session, scenario_id, 1, scenario, reason=reason, account_id=account_id, now=now)
    return scenario_id, 1


def save_next(
    session: Session,
    based_on: Saved,
    scenario: Scenario,
    *,
    reason: str,
    account_id: uuid.UUID,
    now: datetime,
) -> int:
    """Store the version after this one, unless somebody else already did."""
    if scenario == based_on.scenario:
        raise ConflictError(f"Nothing differs from version {based_on.version}.")
    version = based_on.version + 1
    if not _insert(session, based_on.id, version, scenario, reason=reason, account_id=account_id, now=now):
        raise ConflictError(f"Version {version} exists already. Start again from the latest version.")
    return version


def _insert(
    session: Session,
    scenario_id: uuid.UUID,
    version: int,
    scenario: Scenario,
    *,
    reason: str,
    account_id: uuid.UUID,
    now: datetime,
) -> bool:
    statement = (
        insert(ScenarioVersionRow)
        .values(
            scenario_id=scenario_id,
            version=version,
            content=scenario.model_dump(mode="json"),
            reason=reason,
            account_id=account_id,
            at=now,
        )
        .on_conflict_do_nothing()
        .returning(ScenarioVersionRow.version)
    )
    return session.scalar(statement) is not None


def list_latest(session: Session) -> Sequence[Saved]:
    """The latest version of each scenario, newest first."""
    row = ScenarioVersionRow
    query = (
        select(row, Account.name)
        .join(Account, Account.id == row.account_id)
        .ext(distinct_on(row.scenario_id))
        .order_by(row.scenario_id, row.version.desc())
    )
    found = [_saved(item, author) for item, author in session.execute(query)]
    return sorted(found, key=lambda item: item.at, reverse=True)


def list_versions(session: Session, scenario_id: uuid.UUID) -> Sequence[Saved]:
    """Every version of a scenario, newest first."""
    row = ScenarioVersionRow
    query = (
        select(row, Account.name)
        .join(Account, Account.id == row.account_id)
        .where(row.scenario_id == scenario_id)
        .order_by(row.version.desc())
    )
    return [_saved(item, author) for item, author in session.execute(query)]


def find(session: Session, scenario_id: uuid.UUID, version: int) -> Saved | None:
    row = session.get(ScenarioVersionRow, (scenario_id, version))
    if row is None:
        return None
    return _saved(row, session.get_one(Account, row.account_id).name)


def _saved(row: ScenarioVersionRow, author: str) -> Saved:
    return Saved(
        id=row.scenario_id,
        version=row.version,
        reason=row.reason,
        author=author,
        at=row.at,
        scenario=Scenario.model_validate(row.content),
    )
