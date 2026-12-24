"""Read access to vulnerabilities."""

from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.orm import Session

from sentinel.intelligence.models import KevEntryRow


@dataclass(frozen=True, slots=True)
class KevFilter:
    search: str | None = None
    ransomware_only: bool = False
    added_from: date | None = None
    added_to: date | None = None
    include_removed: bool = False

    def conditions(self) -> list[ColumnElement[Any]]:
        conditions: list[ColumnElement[Any]] = []
        if not self.include_removed:
            conditions.append(KevEntryRow.removed_at.is_(None))
        if self.search:
            columns = (KevEntryRow.cve_id, KevEntryRow.vendor, KevEntryRow.product, KevEntryRow.name)
            conditions.append(or_(*(column.icontains(self.search, autoescape=True) for column in columns)))
        if self.ransomware_only:
            conditions.append(KevEntryRow.known_ransomware_use.is_(True))
        if self.added_from:
            conditions.append(KevEntryRow.date_added >= self.added_from)
        if self.added_to:
            conditions.append(KevEntryRow.date_added <= self.added_to)
        return conditions


def list_kev_entries(
    session: Session, criteria: KevFilter, limit: int, offset: int
) -> tuple[list[KevEntryRow], int]:
    conditions = criteria.conditions()
    total = session.scalar(select(func.count()).select_from(KevEntryRow).where(*conditions)) or 0
    rows = session.scalars(
        select(KevEntryRow)
        .where(*conditions)
        .order_by(KevEntryRow.date_added.desc(), KevEntryRow.cve_id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(rows), total


def get_kev_entry(session: Session, cve_id: str) -> KevEntryRow | None:
    return session.get(KevEntryRow, cve_id)
