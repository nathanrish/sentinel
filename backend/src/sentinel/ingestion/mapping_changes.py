"""Turns a parsed file of mappings into claims that hold for a period (ADR-024)."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from sentinel.ingestion.domain import ChangeCounts, ParsedPayload, SuspiciousChangeError
from sentinel.ingestion.raw_records import store_raw_records
from sentinel.intelligence.domain import TechniqueClaim
from sentinel.intelligence.models import TechniqueClaimRow
from sentinel.provenance.domain import Classification
from sentinel.provenance.models import SourceRun

# A new edition may correct many mappings, but one that loses most of them is more likely broken.
MAX_WITHDRAWN_SHARE = 0.5


def apply_mappings(
    session: Session, run: SourceRun, observed_at: datetime, file: ParsedPayload[TechniqueClaim]
) -> ChangeCounts:
    current = {
        f"{row.cve_id} {row.type} {row.technique_id}": row
        for row in session.scalars(
            select(TechniqueClaimRow).where(
                TechniqueClaimRow.source_id == run.source_id, TechniqueClaimRow.withdrawn_at.is_(None)
            )
        )
    }
    incoming = {record.record_id: record for record in file.records}
    # An unreadable mapping is still in the file, so its last readable state stays.
    unreadable = {record.record_id for record in file.rejected}
    withdrawn = current.keys() - incoming.keys() - unreadable
    if len(withdrawn) > MAX_WITHDRAWN_SHARE * len(current):
        raise SuspiciousChangeError(
            f"{len(withdrawn)} of {len(current)} mappings are missing, which suggests a broken file."
        )
    added = incoming.keys() - current.keys()
    changed = {
        key
        for key in incoming.keys() & current.keys()
        if (current[key].comment, tuple(current[key].report_urls))
        != (incoming[key].value.comment, incoming[key].value.report_urls)
    }
    for key in withdrawn | changed:
        current[key].withdrawn_at = observed_at
    # Ends the old states before the new ones are inserted, which a unique index requires.
    session.flush()

    records = [record for key, record in incoming.items() if key in added or key in changed]
    raw_ids = store_raw_records(session, run, observed_at, records)
    session.add_all(
        TechniqueClaimRow(
            source_id=run.source_id,
            classification=Classification.SOURCE_CLAIM,
            cve_id=record.value.cve_id,
            technique_id=record.value.technique_id,
            type=record.value.type,
            comment=record.value.comment,
            report_urls=list(record.value.report_urls),
            attack_version=record.value.attack_version,
            raw_record_id=raw_ids[record.record_id],
            observed_at=observed_at,
        )
        for record in records
    )
    return ChangeCounts(len(added), len(changed), len(withdrawn))
