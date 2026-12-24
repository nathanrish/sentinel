"""Projections of the current state of vulnerabilities. They can be rebuilt from raw records."""

import json
import zlib
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    ColumnElement,
    DateTime,
    Dialect,
    ForeignKey,
    Index,
    LargeBinary,
    String,
    TypeDecorator,
    literal_column,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TEXT
from sqlalchemy.orm import Mapped, mapped_column

from sentinel.platform.db import Base

_Timestamp = DateTime(timezone=True)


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
    first_observed_at: Mapped[datetime] = mapped_column(_Timestamp)
    # Set when the entry is no longer in the catalogue.
    removed_at: Mapped[datetime | None] = mapped_column(_Timestamp)


class CompressedJson(TypeDecorator[dict[str, Any]]):
    """JSON that is only read whole, at about a quarter of its size."""

    impl = LargeBinary
    cache_ok = True

    def process_bind_param(self, value: dict[str, Any] | None, dialect: Dialect) -> bytes | None:
        if value is None:
            return None
        return zlib.compress(json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode())

    def process_result_value(self, value: bytes | None, dialect: Dialect) -> dict[str, Any] | None:
        return None if value is None else json.loads(zlib.decompress(value))


def _search_document(table: str = "") -> str:
    """SQL text as PostgreSQL itself writes it, so that Alembic finds the index unchanged.

    The index serves only queries that repeat its exact expression.
    """
    return (
        f"to_tsvector('simple'::regconfig, ((({table}name::text || ' '::text) || {table}products::text)"
        f" || ' '::text) || COALESCE({table}description, ''::character varying)::text)"
    )


class CveRecordRow(Base):
    """The current state of a CVE List record (ADR-018)."""

    __tablename__ = "cve_records"

    # Byte order lets the primary key serve searches by the start of an ID.
    cve_id: Mapped[str] = mapped_column(String(collation="C"), primary_key=True)
    rejected: Mapped[bool]
    issuer: Mapped[str]
    # The title, or the start of the description if there is none.
    name: Mapped[str]
    products: Mapped[str]
    published_at: Mapped[datetime | None] = mapped_column(_Timestamp)
    updated_at: Mapped[datetime] = mapped_column(_Timestamp)
    # The main score, copied here for sorting and filters.
    cvss_score: Mapped[float | None]
    cvss_severity: Mapped[str | None]
    cvss_version: Mapped[str | None]
    cvss_provider: Mapped[str | None]
    # Field values of CvssScore and Weakness, without names. Names would add 30 MB over the whole list.
    scores: Mapped[list[list[Any]]] = mapped_column(JSONB)
    weaknesses: Mapped[list[list[str]]] = mapped_column(JSONB)
    # Copied from the weaknesses. Unlike JSON, an array index gives exact matches, which filters need.
    cwe_ids: Mapped[list[str]] = mapped_column(ARRAY(TEXT))
    # Both are null when the record is older than the detail window.
    description: Mapped[str | None]
    details: Mapped[dict[str, Any] | None] = mapped_column(CompressedJson)
    content_sha256: Mapped[bytes]
    retrieved_at: Mapped[datetime] = mapped_column(_Timestamp)

    __table_args__ = (
        Index("ix_cve_records_newest", published_at.desc().nulls_last(), cve_id.desc()),
        Index("ix_cve_records_search", text(_search_document()), postgresql_using="gin"),
        Index("ix_cve_records_cwe_ids", cwe_ids, postgresql_using="gin"),
    )


CVE_SEARCH_DOCUMENT: ColumnElement[Any] = literal_column(_search_document("cve_records."))
