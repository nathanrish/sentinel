"""Projections of the current state of vulnerabilities. They can be rebuilt from raw records."""

import json
import uuid
import zlib
from datetime import date, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ColumnElement,
    DateTime,
    Dialect,
    ForeignKey,
    Identity,
    Index,
    LargeBinary,
    String,
    TypeDecorator,
    UniqueConstraint,
    and_,
    literal_column,
    or_,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, BIGINT, JSONB, REAL, TEXT
from sqlalchemy.orm import Mapped, mapped_column

from sentinel.intelligence.domain import AttackRelationshipType, CvssScore, NvdAnalysis, TechniqueClaimType
from sentinel.intelligence.naming import MergeMethod
from sentinel.platform.db import REBUILT, Base
from sentinel.provenance.domain import Classification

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
    # The main score, for sorting and filters. It is NVD's if nobody in the CVE List gave one (ADR-022).
    cvss_score: Mapped[float | None]
    cvss_severity: Mapped[str | None]
    cvss_version: Mapped[str | None]
    cvss_provider: Mapped[str | None]
    # Field values of CvssScore and Weakness, without names. Names would add 30 MB over the whole list.
    scores: Mapped[list[list[Any]]] = mapped_column(JSONB)
    weaknesses: Mapped[list[list[str]]] = mapped_column(JSONB)
    # From the weaknesses and from NVD. Unlike JSON, an array index gives exact matches, which filters need.
    cwe_ids: Mapped[list[str]] = mapped_column(ARRAY(TEXT))
    # Both are null when the record is older than the detail window.
    description: Mapped[str | None]
    details: Mapped[dict[str, Any] | None] = mapped_column(CompressedJson)
    content_sha256: Mapped[bytes]
    retrieved_at: Mapped[datetime] = mapped_column(_Timestamp)

    __table_args__ = (
        Index("ix_cve_records_published_at", published_at.desc().nulls_last()),
        Index("ix_cve_records_search", text(_search_document()), postgresql_using="gin"),
        Index("ix_cve_records_cwe_ids", cwe_ids, postgresql_using="gin"),
        REBUILT,
    )


CVE_SEARCH_DOCUMENT: ColumnElement[Any] = literal_column(_search_document("cve_records."))


class NvdBlockRow(Base):
    """NVD's analysis of up to 1,000 CVEs whose IDs differ only in the last three digits (ADR-022)."""

    __tablename__ = "nvd_blocks"
    __table_args__ = REBUILT

    prefix: Mapped[str] = mapped_column(String(collation="C"), primary_key=True)
    # An entry of `nvd_entry` for each of the three digits.
    entries: Mapped[dict[str, Any]] = mapped_column(CompressedJson)


def nvd_entry(analysis: NvdAnalysis) -> list[Any]:
    """An analysis without field names, which would double the size."""
    scores = [[score.version, score.score, score.vector] for score in analysis.scores]
    return [analysis.status, analysis.updated_at.isoformat(), scores, list(analysis.cwe_ids)]


def read_nvd_entry(cve_id: str, entry: list[Any]) -> NvdAnalysis:
    status, updated_at, scores, cwe_ids = entry
    return NvdAnalysis(
        cve_id=cve_id,
        status=status,
        updated_at=datetime.fromisoformat(updated_at),
        scores=tuple(CvssScore("NVD", *score) for score in scores),
        cwe_ids=tuple(cwe_ids),
    )


class NvdSyncRow(Base):
    """How far the collection of NVD got. There is one row."""

    __tablename__ = "nvd_sync"
    __table_args__ = (CheckConstraint("id = 1", name="single"), REBUILT)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    # The position in the first load, or null once that is complete.
    next_index: Mapped[int | None]
    synced_until: Mapped[datetime] = mapped_column(_Timestamp)


class EpssDayRow(Base):
    """A daily EPSS file that was read (ADR-019)."""

    __tablename__ = "epss_days"
    __table_args__ = REBUILT

    day: Mapped[date] = mapped_column(primary_key=True)
    model_version: Mapped[str]
    content_sha256: Mapped[bytes]
    retrieved_at: Mapped[datetime] = mapped_column(_Timestamp)


class EpssBlockRow(Base):
    """The current scores of up to 1,000 CVEs whose IDs differ only in the last three digits."""

    __tablename__ = "epss_blocks"
    __table_args__ = REBUILT

    # The CVE ID without those digits, which are the position in the arrays.
    prefix: Mapped[str] = mapped_column(String(collation="C"), primary_key=True)
    scores: Mapped[list[float | None]] = mapped_column(ARRAY(REAL))
    percentiles: Mapped[list[float | None]] = mapped_column(ARRAY(REAL))


class EpssChangeRow(Base):
    """A day on which the score of a CVE changed. The score is null if the source stopped giving one."""

    __tablename__ = "epss_changes"
    __table_args__ = REBUILT

    cve_id: Mapped[str] = mapped_column(String(collation="C"), primary_key=True)
    day: Mapped[date] = mapped_column(primary_key=True)
    score: Mapped[float | None] = mapped_column(REAL)


class AttackReleaseRow(Base):
    """A release of ATT&CK that was loaded (ADR-020)."""

    __tablename__ = "attack_releases"
    __table_args__ = REBUILT

    # Counts the loaded releases, oldest first.
    number: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    version: Mapped[str] = mapped_column(unique=True)
    released_at: Mapped[datetime] = mapped_column(_Timestamp)
    retrieved_at: Mapped[datetime] = mapped_column(_Timestamp)
    source_url: Mapped[str]
    content_sha256: Mapped[bytes]
    # MITRE's notice, which its terms require on every copy.
    copyright: Mapped[str]


class _InReleases:
    """A state that holds from one release until another, which has a different state or none."""

    first_release: Mapped[int] = mapped_column(ForeignKey("attack_releases.number"))
    # Null while the state is current.
    until_release: Mapped[int | None] = mapped_column(ForeignKey("attack_releases.number"))
    content_sha256: Mapped[bytes]

    @classmethod
    def in_release(cls, number: int) -> ColumnElement[bool]:
        return and_(cls.first_release <= number, or_(cls.until_release.is_(None), cls.until_release > number))


class AttackObjectRow(_InReleases, Base):
    __tablename__ = "attack_objects"
    __table_args__ = (UniqueConstraint("entity_id", "first_release"), Index(None, "attack_id"), REBUILT)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    entity_id: Mapped[int] = mapped_column(ForeignKey("entities.id"))
    kind: Mapped[str]
    attack_id: Mapped[str] = mapped_column(String(collation="C"))
    name: Mapped[str]
    description: Mapped[str]
    aliases: Mapped[list[str]] = mapped_column(ARRAY(TEXT))
    tactics: Mapped[list[str]] = mapped_column(ARRAY(TEXT))
    platforms: Mapped[list[str]] = mapped_column(ARRAY(TEXT))
    parent_id: Mapped[str | None]
    replaced_by: Mapped[str | None]
    revoked: Mapped[bool]
    deprecated: Mapped[bool]
    url: Mapped[str]
    updated_at: Mapped[datetime] = mapped_column(_Timestamp)
    reference_ids: Mapped[list[int]] = mapped_column(ARRAY(BIGINT))


class AttackReferenceRow(Base):
    """A report that ATT&CK cites. Most are cited many times."""

    __tablename__ = "attack_references"
    __table_args__ = REBUILT

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    content_sha256: Mapped[bytes] = mapped_column(unique=True)
    name: Mapped[str]
    citation: Mapped[str]
    url: Mapped[str]


def _one_of(column: str, values: type[StrEnum]) -> str:
    return f"{column} IN ({', '.join(repr(item.value) for item in values)})"


class AttackRelationshipRow(_InReleases, Base):
    """What a source says about two objects. The database refuses one without a type or evidence."""

    __tablename__ = "attack_relationships"
    __table_args__ = (
        UniqueConstraint("stix_id", "first_release"),
        CheckConstraint(_one_of("type", AttackRelationshipType), name="type"),
        CheckConstraint(_one_of("classification", Classification), name="classification"),
        CheckConstraint("cardinality(reference_ids) > 0", name="evidence"),
        REBUILT,
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    stix_id: Mapped[uuid.UUID]
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.id"))
    classification: Mapped[str]
    type: Mapped[str]
    from_entity_id: Mapped[int] = mapped_column(ForeignKey("entities.id"), index=True)
    to_entity_id: Mapped[int] = mapped_column(ForeignKey("entities.id"), index=True)
    description: Mapped[str]
    reference_ids: Mapped[list[int]] = mapped_column(ARRAY(BIGINT))


class _Stated:
    """What a source says, for as long as it says so."""

    observed_at: Mapped[datetime] = mapped_column(_Timestamp)
    # Null while the source says so.
    withdrawn_at: Mapped[datetime | None] = mapped_column(_Timestamp)

    @classmethod
    def known_at(cls, moment: datetime | None) -> ColumnElement[bool]:
        """Whether SENTINEL knew of it, and it was not withdrawn. None means now."""
        if moment is None:
            return cls.withdrawn_at.is_(None)
        return and_(cls.observed_at <= moment, or_(cls.withdrawn_at.is_(None), cls.withdrawn_at > moment))


class TechniqueClaimRow(_Stated, Base):
    """What a source says about a CVE and a technique, for as long as it says so (ADR-024)."""

    __tablename__ = "technique_claims"
    __table_args__ = (
        CheckConstraint(_one_of("type", TechniqueClaimType), name="type"),
        CheckConstraint(_one_of("classification", Classification), name="classification"),
        CheckConstraint("cardinality(report_urls) > 0", name="evidence"),
        Index(
            "uq_technique_claims_current",
            "cve_id",
            "technique_id",
            "type",
            "source_id",
            unique=True,
            postgresql_where=text("withdrawn_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.id"))
    classification: Mapped[str]
    cve_id: Mapped[str] = mapped_column(String(collation="C"))
    # As the source names it. Later releases of ATT&CK may have revoked it.
    technique_id: Mapped[str] = mapped_column(String(collation="C"), index=True)
    type: Mapped[str]
    comment: Mapped[str]
    report_urls: Mapped[list[str]] = mapped_column(ARRAY(TEXT))
    # The release for which the source first stated it in this form.
    attack_version: Mapped[str]
    raw_record_id: Mapped[int] = mapped_column(ForeignKey("raw_records.id"))


class ProductRow(Base):
    """A product as a source spells it, under the vendor as the source spells it (ADR-025)."""

    __tablename__ = "products"

    entity_id: Mapped[int] = mapped_column(ForeignKey("entities.id"), primary_key=True, autoincrement=False)
    vendor_id: Mapped[int] = mapped_column(ForeignKey("entities.id"), index=True)
    name: Mapped[str]


class EntityMergeRow(Base):
    """A decision to show one entity as another, for as long as it holds. Neither entity changes."""

    __tablename__ = "entity_merges"
    __table_args__ = (
        CheckConstraint(_one_of("method", MergeMethod), name="method"),
        CheckConstraint("entity_id <> into_id", name="two_entities"),
        CheckConstraint("(method = 'review') = (source_url IS NOT NULL)", name="evidence"),
        Index(
            "uq_entity_merges_current",
            "entity_id",
            unique=True,
            postgresql_where=text("ended_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    entity_id: Mapped[int] = mapped_column(ForeignKey("entities.id"))
    into_id: Mapped[int] = mapped_column(ForeignKey("entities.id"))
    method: Mapped[str]
    reason: Mapped[str]
    source_url: Mapped[str | None]
    merged_at: Mapped[datetime] = mapped_column(_Timestamp)
    ended_at: Mapped[datetime | None] = mapped_column(_Timestamp)


class AffectedEntityRow(_Stated, Base):
    """A source names a product, or a vendor alone, as affected by an exploited CVE."""

    __tablename__ = "affected_entities"
    __table_args__ = (
        Index(
            "uq_affected_entities_current",
            "cve_id",
            "source_id",
            "entity_id",
            unique=True,
            postgresql_where=text("withdrawn_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    cve_id: Mapped[str] = mapped_column(ForeignKey("kev_entries.cve_id"))
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.id"))
    entity_id: Mapped[int] = mapped_column(ForeignKey("entities.id"), index=True)


class ActorRecordRow(_Stated, Base):
    """A threat actor as one source describes it. Never merged with another source's (ADR-027)."""

    __tablename__ = "actor_records"
    __table_args__ = (
        CheckConstraint(_one_of("classification", Classification), name="classification"),
        CheckConstraint("cardinality(report_urls) > 0", name="evidence"),
        Index(
            "uq_actor_records_current",
            "source_id",
            "key",
            unique=True,
            postgresql_where=text("withdrawn_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.id"))
    classification: Mapped[str]
    # The source's own ID.
    key: Mapped[str]
    name: Mapped[str]
    aliases: Mapped[list[str]] = mapped_column(ARRAY(TEXT))
    # Every name in the form in which names are compared.
    name_keys: Mapped[list[str]] = mapped_column(ARRAY(TEXT))
    report_urls: Mapped[list[str]] = mapped_column(ARRAY(TEXT))
    raw_record_id: Mapped[int] = mapped_column(ForeignKey("raw_records.id"))


class CertificateRow(_Stated, Base):
    """A TLS certificate that a source links to malware, for as long as it lists it (ADR-031)."""

    __tablename__ = "certificates"
    __table_args__ = (
        CheckConstraint(_one_of("classification", Classification), name="classification"),
        CheckConstraint("sha1 ~ '^[0-9a-f]{40}$'", name="sha1"),
        CheckConstraint("(family IS NULL) = (family_key IS NULL)", name="family"),
        Index(
            "uq_certificates_current",
            "source_id",
            "sha1",
            unique=True,
            postgresql_where=text("withdrawn_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.id"))
    classification: Mapped[str]
    sha1: Mapped[str]
    # By the source.
    listed_at: Mapped[datetime] = mapped_column(_Timestamp)
    reason: Mapped[str]
    family: Mapped[str | None]
    # The family in the form in which names are compared.
    family_key: Mapped[str | None]
    # The collection that found it.
    first_run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("source_runs.id"))
