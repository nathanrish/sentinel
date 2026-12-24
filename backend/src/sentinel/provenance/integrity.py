"""Checks that what was collected can still be proven, for example after a restore."""

from dataclasses import dataclass

from sqlalchemy import select

from sentinel.platform.db import SessionFactory
from sentinel.provenance.models import RawRecord, SourceRun
from sentinel.provenance.snapshots import SnapshotIntegrityError, SnapshotStore


@dataclass(frozen=True, slots=True)
class IntegrityReport:
    snapshots: int
    raw_records: int
    problems: tuple[str, ...]


def check_integrity(sessions: SessionFactory, store: SnapshotStore) -> IntegrityReport:
    """Read every snapshot that a run used, and find raw records that have none."""
    with sessions() as session:
        digests = session.scalars(
            select(SourceRun.snapshot_sha256)
            .where(SourceRun.snapshot_sha256.is_not(None))
            .distinct()
            .order_by(SourceRun.snapshot_sha256)
        ).all()
        records = session.execute(
            select(RawRecord.source_id, RawRecord.record_id, SourceRun.snapshot_sha256)
            .join(SourceRun, SourceRun.id == RawRecord.first_run_id)
            .order_by(RawRecord.id)
        ).all()
    broken = {}
    for digest in digests:
        try:
            store.get(digest or "")
        except FileNotFoundError:
            broken[digest] = "is missing"
        except SnapshotIntegrityError:
            broken[digest] = "does not match its digest"
    problems = [f"Snapshot {digest} {problem}." for digest, problem in broken.items()]
    problems += [
        f"Raw record {source_id} {record_id} has no intact snapshot."
        for source_id, record_id, digest in records
        if digest is None or digest in broken
    ]
    return IntegrityReport(len(digests), len(records), tuple(problems))
