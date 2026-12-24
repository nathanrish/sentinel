"""Projections of the current state of vulnerabilities. They can be rebuilt from raw records."""

from datetime import date, datetime

from sqlalchemy import DateTime, ForeignKey, Index
from sqlalchemy.dialects.postgresql import ARRAY, TEXT
from sqlalchemy.orm import Mapped, mapped_column

from sentinel.platform.db import Base


class KevEntryRow(Base):
    __tablename__ = "kev_entries"
    __table_args__ = (Index("ix_kev_entries_newest", "date_added", "cve_id"),)

    cve_id: Mapped[str] = mapped_column(primary_key=True)
    entity_id: Mapped[int] = mapped_column(ForeignKey("entities.id"), unique=True)
    raw_record_id: Mapped[int] = mapped_column(ForeignKey("raw_records.id"))
    vendor: Mapped[str]
    product: Mapped[str]
    name: Mapped[str]
    description: Mapped[str]
    required_action: Mapped[str]
    date_added: Mapped[date]
    due_date: Mapped[date | None]
    known_ransomware_use: Mapped[bool | None]
    cwes: Mapped[list[str]] = mapped_column(ARRAY(TEXT))
    notes: Mapped[str]
    first_observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Set when the entry is no longer in the catalogue.
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
