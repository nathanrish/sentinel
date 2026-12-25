"""Tables that record sources, collection runs and the facts drawn from them.

Snapshots, raw records, events and evidence are append-only. A database trigger rejects changes (ADR-013).
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Identity, Index, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from sentinel.platform.db import Base
from sentinel.provenance.domain import EVENT_SCHEMA_VERSION, Classification, RunStatus

_Timestamp = DateTime(timezone=True)


def _one_of(column: str, values: type[Classification] | type[RunStatus]) -> str:
    return f"{column} IN ({', '.join(repr(item.value) for item in values)})"


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    homepage_url: Mapped[str]
    licence: Mapped[str]


class SourceRun(Base):
    __tablename__ = "source_runs"
    __table_args__ = (
        CheckConstraint(_one_of("status", RunStatus), name="status"),
        CheckConstraint("(status = 'running') = (finished_at IS NULL)", name="finished"),
        Index(None, "source_id", "started_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.id"))
    status: Mapped[str] = mapped_column(default=RunStatus.RUNNING)
    started_at: Mapped[datetime] = mapped_column(_Timestamp)
    finished_at: Mapped[datetime | None] = mapped_column(_Timestamp)
    retrieved_at: Mapped[datetime | None] = mapped_column(_Timestamp)
    source_released_at: Mapped[datetime | None] = mapped_column(_Timestamp)
    source_version: Mapped[str | None]
    snapshot_sha256: Mapped[str | None]
    records_seen: Mapped[int | None]
    records_added: Mapped[int | None]
    records_changed: Mapped[int | None]
    records_removed: Mapped[int | None]
    records_rejected: Mapped[int | None]
    error_code: Mapped[str | None]
    error_summary: Mapped[str | None]


class Snapshot(Base):
    __tablename__ = "snapshots"

    sha256: Mapped[str] = mapped_column(primary_key=True)
    # Compressed with gzip. The digest is of the content before compression.
    content: Mapped[bytes]


class Backup(Base):
    """A copy of the database that was stored elsewhere and read back."""

    __tablename__ = "backups"

    name: Mapped[str] = mapped_column(primary_key=True)
    taken_at: Mapped[datetime] = mapped_column(_Timestamp)
    size_bytes: Mapped[int]
    sha256: Mapped[str]


class RawRecord(Base):
    __tablename__ = "raw_records"
    __table_args__ = (UniqueConstraint("source_id", "record_id", "content_sha256"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.id"))
    record_id: Mapped[str]
    content_sha256: Mapped[str]
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    first_run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("source_runs.id"))
    retrieved_at: Mapped[datetime] = mapped_column(_Timestamp)


class Entity(Base):
    __tablename__ = "entities"
    __table_args__ = (UniqueConstraint("entity_type", "key"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    entity_type: Mapped[str]
    key: Mapped[str]


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint(_one_of("classification", Classification), name="classification"),
        Index(None, "entity_id", "observed_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    event_type: Mapped[str]
    entity_id: Mapped[int] = mapped_column(ForeignKey("entities.id"))
    # When it happened, if the source says so. Null means unknown.
    event_time: Mapped[datetime | None] = mapped_column(_Timestamp)
    # When SENTINEL learned of it. Forecasting uses this to avoid seeing the future.
    observed_at: Mapped[datetime] = mapped_column(_Timestamp)
    classification: Mapped[str]
    attributes: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    schema_version: Mapped[str] = mapped_column(default=EVENT_SCHEMA_VERSION)


class Evidence(Base):
    __tablename__ = "evidence"
    __table_args__ = (UniqueConstraint("event_id", "raw_record_id"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("events.id"))
    raw_record_id: Mapped[int] = mapped_column(ForeignKey("raw_records.id"), index=True)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("source_runs.id"))
    source_url: Mapped[str]
