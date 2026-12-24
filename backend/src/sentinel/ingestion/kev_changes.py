"""Turns a parsed KEV catalogue into raw records, events, evidence and the current KEV list."""

from collections.abc import Mapping, Sequence
from dataclasses import asdict
from datetime import UTC, datetime, time
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from sentinel.ingestion.adapters import kev
from sentinel.ingestion.domain import ChangeCounts, ParsedPayload, SourceRecord, SuspiciousChangeError
from sentinel.intelligence.domain import KevEntry, KevEventType
from sentinel.intelligence.models import KevEntryRow
from sentinel.provenance.domain import Classification
from sentinel.provenance.models import Entity, Event, Evidence, RawRecord, SourceRun

# CISA rarely removes entries. A larger drop is far more likely to be a broken feed.
MAX_REMOVED_SHARE = 0.10

type _Record = SourceRecord[KevEntry]
type _Current = Mapping[str, tuple[KevEntryRow, str]]


def apply_kev_catalogue(
    session: Session, run: SourceRun, observed_at: datetime, catalogue: ParsedPayload[KevEntry]
) -> ChangeCounts:
    return _KevWriter(session, run, observed_at).apply(catalogue)


def _find_removed(
    current: _Current,
    incoming: Mapping[str, _Record],
    catalogue: ParsedPayload[KevEntry],
) -> list[KevEntryRow]:
    listed = [row for row, _ in current.values() if row.removed_at is None]
    missing = [row for row in listed if row.cve_id not in incoming]
    if len(missing) > MAX_REMOVED_SHARE * len(listed):
        raise SuspiciousChangeError(
            f"{len(missing)} of {len(listed)} listed entries are missing, which suggests a broken feed."
        )
    # A rejected entry may be one that looks missing, so removals wait for a clean catalogue.
    return [] if catalogue.rejected else missing


class _KevWriter:
    """Writes what one run observed."""

    def __init__(self, session: Session, run: SourceRun, observed_at: datetime) -> None:
        self._session = session
        self._run = run
        self._observed_at = observed_at

    def apply(self, catalogue: ParsedPayload[KevEntry]) -> ChangeCounts:
        current = self._load_current()
        incoming = {record.record_id: record for record in catalogue.records}
        removed = _find_removed(current, incoming, catalogue)

        changes: dict[KevEventType, list[_Record]] = {KevEventType.LISTED: [], KevEventType.AMENDED: []}
        for cve_id, record in incoming.items():
            row, known_hash = current.get(cve_id, (None, None))
            if row is None or row.removed_at is not None:
                changes[KevEventType.LISTED].append(record)
            elif known_hash != record.content_sha256:
                changes[KevEventType.AMENDED].append(record)

        for event_type, records in changes.items():
            self._store(event_type, records, current)
        for row in removed:
            # The last known record is the evidence. The run's snapshot shows the entry is gone.
            self._record_event(KevEventType.REMOVED, row.entity_id, row.raw_record_id)
            row.removed_at = self._observed_at

        return ChangeCounts(
            added=len(changes[KevEventType.LISTED]),
            changed=len(changes[KevEventType.AMENDED]),
            removed=len(removed),
        )

    def _load_current(self) -> _Current:
        rows = self._session.execute(
            select(KevEntryRow, RawRecord.content_sha256).join(
                RawRecord, RawRecord.id == KevEntryRow.raw_record_id
            )
        )
        return {row.cve_id: (row, content_sha256) for row, content_sha256 in rows}

    def _store(self, event_type: KevEventType, records: Sequence[_Record], current: _Current) -> None:
        if not records:
            return
        raw_ids = self._store_raw_records(records)
        entity_ids = self._store_entities([record.record_id for record in records])
        for record in records:
            cve_id, entry = record.record_id, record.value
            # CISA dates listings only. For other changes the time is unknown.
            event_time = (
                datetime.combine(entry.date_added, time(), UTC) if event_type is KevEventType.LISTED else None
            )
            self._record_event(event_type, entity_ids[cve_id], raw_ids[cve_id], event_time)

            values = asdict(entry) | {"cwes": list(entry.cwes), "raw_record_id": raw_ids[cve_id]}
            if cve_id in current:
                row, _ = current[cve_id]
                for name, value in values.items():
                    setattr(row, name, value)
                row.removed_at = None
            else:
                self._session.add(
                    KevEntryRow(entity_id=entity_ids[cve_id], first_observed_at=self._observed_at, **values)
                )

    def _store_raw_records(self, records: Sequence[_Record]) -> dict[str, int]:
        """Insert what is new. An entry may return to earlier content, whose record already exists."""
        hashes = {record.record_id: record.content_sha256 for record in records}
        self._session.execute(
            insert(RawRecord).on_conflict_do_nothing(),
            [
                {
                    "source_id": kev.SOURCE_ID,
                    "record_id": record.record_id,
                    "content_sha256": hashes[record.record_id],
                    "payload": dict(record.payload),
                    "first_run_id": self._run.id,
                    "retrieved_at": self._observed_at,
                }
                for record in records
            ],
        )
        stored = self._session.execute(
            select(RawRecord.record_id, RawRecord.content_sha256, RawRecord.id).where(
                RawRecord.source_id == kev.SOURCE_ID, RawRecord.record_id.in_(hashes)
            )
        )
        return {record_id: raw_id for record_id, digest, raw_id in stored if hashes[record_id] == digest}

    def _store_entities(self, cve_ids: Sequence[str]) -> dict[str, int]:
        self._session.execute(
            insert(Entity).on_conflict_do_nothing(), [{"entity_type": "cve", "key": key} for key in cve_ids]
        )
        stored = self._session.execute(
            select(Entity.key, Entity.id).where(Entity.entity_type == "cve", Entity.key.in_(cve_ids))
        )
        return {key: entity_id for key, entity_id in stored}

    def _record_event(
        self, event_type: KevEventType, entity_id: int, raw_record_id: int, event_time: datetime | None = None
    ) -> None:
        event = Event(
            id=uuid4(),
            event_type=event_type,
            entity_id=entity_id,
            event_time=event_time,
            observed_at=self._observed_at,
            classification=Classification.OBSERVED,
        )
        evidence = Evidence(
            event_id=event.id,
            raw_record_id=raw_record_id,
            run_id=self._run.id,
            source_url=kev.HOMEPAGE_URL,
        )
        self._session.add_all([event, evidence])
