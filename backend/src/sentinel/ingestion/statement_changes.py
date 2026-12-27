"""Turns a parsed file of statements into rows that hold for as long as the source repeats them."""

from collections.abc import Callable, Mapping
from datetime import datetime

from sqlalchemy.orm import Session

from sentinel.ingestion.domain import ChangeCounts, ParsedPayload, SourceRecord, SuspiciousChangeError
from sentinel.ingestion.raw_records import store_raw_records
from sentinel.intelligence.models import ActorRecordRow, CertificateRow, TechniqueClaimRow
from sentinel.provenance.models import SourceRun

# A new edition may correct many entries, but one that loses most of them is more likely broken.
MAX_WITHDRAWN_SHARE = 0.5


def apply_statements[T, R: (ActorRecordRow, TechniqueClaimRow)](
    session: Session,
    run: SourceRun,
    observed_at: datetime,
    file: ParsedPayload[T],
    *,
    # The rows that hold now, by the ID of their record.
    current: Mapping[str, R],
    says_the_same: Callable[[R, T], bool],
    # Makes a row from a record ID, its value and its raw record.
    build: Callable[[str, T, int], R],
) -> ChangeCounts:
    records, counts = end_old_states(session, observed_at, file, current=current, says_the_same=says_the_same)
    raw_ids = store_raw_records(session, run, observed_at, records)
    session.add_all(build(record.record_id, record.value, raw_ids[record.record_id]) for record in records)
    return counts


def end_old_states[T, R: (ActorRecordRow, CertificateRow, TechniqueClaimRow)](
    session: Session,
    observed_at: datetime,
    file: ParsedPayload[T],
    *,
    current: Mapping[str, R],
    says_the_same: Callable[[R, T], bool],
) -> tuple[list[SourceRecord[T]], ChangeCounts]:
    """Withdraw what the source no longer says, and return the records that need a new row."""
    incoming = {record.record_id: record for record in file.records}
    # An unreadable entry is still in the file, so its last readable state stays.
    unreadable = {record.record_id for record in file.rejected}
    withdrawn = current.keys() - incoming.keys() - unreadable
    if len(withdrawn) > MAX_WITHDRAWN_SHARE * len(current):
        raise SuspiciousChangeError(
            f"{len(withdrawn)} of {len(current)} entries are missing, which suggests a broken file."
        )
    added = incoming.keys() - current.keys()
    changed = {
        key
        for key in incoming.keys() & current.keys()
        if not says_the_same(current[key], incoming[key].value)
    }
    for key in withdrawn | changed:
        current[key].withdrawn_at = observed_at
    # Ends the old states before the new ones are inserted, which a unique index requires.
    session.flush()

    records = [record for key, record in incoming.items() if key in added or key in changed]
    return records, ChangeCounts(len(added), len(changed), len(withdrawn))
