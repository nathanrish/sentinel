"""Keeps the source's own form of each record."""

from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from sentinel.ingestion.domain import SourceRecord
from sentinel.provenance.models import RawRecord, SourceRun


def store_raw_records(
    session: Session, run: SourceRun, retrieved_at: datetime, records: Sequence[SourceRecord[Any]]
) -> dict[str, int]:
    """Insert what is new and return the row of each record ID.

    A record may return to earlier content, whose row already exists.
    """
    hashes = {record.record_id: record.content_sha256 for record in records}
    if not hashes:
        return {}
    session.execute(
        insert(RawRecord).on_conflict_do_nothing(),
        [
            {
                "source_id": run.source_id,
                "record_id": record.record_id,
                "content_sha256": hashes[record.record_id],
                "payload": dict(record.payload),
                "first_run_id": run.id,
                "retrieved_at": retrieved_at,
            }
            for record in records
        ],
    )
    stored = session.execute(
        select(RawRecord.record_id, RawRecord.content_sha256, RawRecord.id).where(
            RawRecord.source_id == run.source_id, RawRecord.record_id.in_(hashes)
        )
    )
    return {record_id: raw_id for record_id, digest, raw_id in stored if hashes[record_id] == digest}
