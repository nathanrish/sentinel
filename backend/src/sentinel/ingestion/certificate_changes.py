"""Stores what a list of certificates says. No raw records, since the rows hold every field (ADR-031)."""

from datetime import datetime

from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from sentinel.ingestion.domain import ChangeCounts, ParsedPayload
from sentinel.ingestion.statement_changes import end_old_states
from sentinel.intelligence.domain import CertificateListing
from sentinel.intelligence.models import CertificateRow
from sentinel.intelligence.naming import fold
from sentinel.provenance.domain import Classification
from sentinel.provenance.models import SourceRun


def apply_certificates(
    session: Session, run: SourceRun, observed_at: datetime, file: ParsedPayload[CertificateListing]
) -> ChangeCounts:
    rows = session.scalars(
        select(CertificateRow).where(CertificateRow.source_id == run.source_id, CertificateRow.known_at(None))
    )
    records, counts = end_old_states(
        session,
        observed_at,
        file,
        current={row.sha1: row for row in rows},
        says_the_same=lambda row, item: (row.listed_at, row.reason) == (item.listed_at, item.reason),
    )
    if records:
        session.execute(
            insert(CertificateRow),
            [
                {
                    "source_id": run.source_id,
                    "classification": Classification.SOURCE_CLAIM,
                    "sha1": record.value.sha1,
                    "listed_at": record.value.listed_at,
                    "reason": record.value.reason,
                    "family": record.value.family,
                    "family_key": fold(record.value.family) if record.value.family else None,
                    "first_run_id": run.id,
                    "observed_at": observed_at,
                }
                for record in records
            ],
        )
    return counts
