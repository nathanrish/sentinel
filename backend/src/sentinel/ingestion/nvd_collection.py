"""Collects NVD's own analysis: every record once, then what changed since (ADR-021)."""

import logging
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import Engine, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from sentinel.ingestion.adapters import nvd
from sentinel.ingestion.cve_filters import FILTER_COLUMNS, filter_columns
from sentinel.ingestion.domain import PartialPayloadError
from sentinel.ingestion.fetching import Fetcher
from sentinel.ingestion.runs import CollectionResult, RunRecorder, utc_now
from sentinel.ingestion.storage import require_space
from sentinel.intelligence.domain import NvdAnalysis
from sentinel.intelligence.models import CveRecordRow, NvdBlockRow, NvdSyncRow, nvd_entry
from sentinel.platform.db import build_session_factory
from sentinel.provenance.domain import RunStatus

logger = logging.getLogger(__name__)

# Reads a little again, because a change may be published slightly later than its own time.
_OVERLAP = timedelta(hours=1)
_MOST_PAGES = 10
_SHORTEST_RANGE = timedelta(minutes=1)


@dataclass(frozen=True, slots=True)
class _NvdSource:
    id: str = nvd.SOURCE_ID
    name: str = nvd.SOURCE_NAME
    homepage_url: str = nvd.HOMEPAGE_URL
    licence: str = nvd.LICENCE


@dataclass(slots=True)
class _Progress:
    seen: int = 0
    added: int = 0
    changed: int = 0
    rejected: int = 0


class NvdCollector:
    def __init__(
        self,
        engine: Engine,
        fetcher: Fetcher,
        database_limit_mb: int | None = None,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._runs = RunRecorder(engine, clock)
        self._sessions = build_session_factory(engine)
        self._fetcher = fetcher
        self._database_limit_mb = database_limit_mb
        self._clock = clock

    def collect(self) -> CollectionResult:
        return self._runs.record(_NvdSource(), self._run)

    def _run(self, run_id: UUID) -> None:
        progress = _Progress()
        next_index, synced_until = self._position()
        if next_index is not None:
            self._read_all(next_index, progress)
        now = self._clock()
        if now - synced_until >= nvd.SHORTEST_INTERVAL:
            self._read_changes(synced_until - _OVERLAP, now, progress)
            synced_until = now

        self._runs.update(
            run_id,
            status=RunStatus.SUCCEEDED,
            finished_at=self._clock(),
            retrieved_at=self._clock(),
            source_version=f"changes to {synced_until:%Y-%m-%d %H:%M}",
            source_released_at=synced_until,
            records_seen=progress.seen,
            records_added=progress.added,
            records_changed=progress.changed,
            records_removed=0,
            records_rejected=progress.rejected,
        )
        logger.info("collection succeeded", extra={"source": nvd.SOURCE_ID, "records": progress.seen})

    def _position(self) -> tuple[int | None, datetime]:
        with self._sessions.begin() as session:
            state = session.get(NvdSyncRow, 1)
            if state is None:
                # What changes while the first load runs is read after it.
                state = NvdSyncRow(id=1, next_index=0, synced_until=self._clock())
                session.add(state)
            return state.next_index, state.synced_until

    def _read_all(self, start: int, progress: _Progress) -> None:
        """Read every record. The position is saved with each page, so a later run goes on from there."""
        total = start + 1
        while start < total:
            page = self._fetch(start)
            total = page.total
            start += page.size
            with self._sessions.begin() as session:
                _save(session, page, progress)
                _state(session).next_index = start if start < total else None

    def _read_changes(self, start: datetime, until: datetime, progress: _Progress) -> None:
        """Read what changed, one range after another. The position is saved with each range."""
        while start < until:
            end = min(start + nvd.LONGEST_RANGE, until)
            total = self._fetch(0, (start, end)).total
            # NVD sometimes changes most of its records at once. A run must be able to finish a range.
            while total > _MOST_PAGES * nvd.PAGE_SIZE and end - start > _SHORTEST_RANGE:
                end = start + (end - start) / 2
                total = self._fetch(0, (start, end)).total
            # A record that changes again leaves the range, and those after it move up. Reading from the
            # last page to the first misses none of them.
            for index in reversed(range(0, total, nvd.PAGE_SIZE)):
                page = self._fetch(index, (start, end))
                with self._sessions.begin() as session:
                    _save(session, page, progress)
            with self._sessions.begin() as session:
                state = _state(session)
                state.synced_until = max(state.synced_until, end)
            start = end

    def _fetch(self, start: int, changed: tuple[datetime, datetime] | None = None) -> nvd.Page:
        require_space(self._sessions, self._database_limit_mb)
        page = nvd.parse_page(self._fetcher.fetch(nvd.page_url(start, changed)))
        if page.size != max(0, min(nvd.PAGE_SIZE, page.total - start)):
            raise PartialPayloadError(f"NVD sent {page.size} records from {start} on, of {page.total}.")
        return page


def _state(session: Session) -> NvdSyncRow:
    return session.get_one(NvdSyncRow, 1)


def _save(session: Session, page: nvd.Page, progress: _Progress) -> None:
    progress.seen += page.size
    progress.rejected += len(page.rejected)
    for rejected in page.rejected:
        logger.warning(
            "record rejected",
            extra={"source": nvd.SOURCE_ID, "record_id": rejected.record_id, "reason": rejected.reason},
        )
    new: dict[str, dict[str, NvdAnalysis]] = defaultdict(dict)
    for analysis in page.analyses:
        new[analysis.cve_id[:-3]][analysis.cve_id[-3:]] = analysis
    stored = {
        row.prefix: row.entries
        for row in session.scalars(select(NvdBlockRow).where(NvdBlockRow.prefix.in_(new)))
    }
    rows = []
    for prefix, items in new.items():
        entries = dict(stored.get(prefix, {}))
        for digits, analysis in items.items():
            entry = nvd_entry(analysis)
            if digits not in entries:
                progress.added += 1
            elif entries[digits] != entry:
                progress.changed += 1
            entries[digits] = entry
        if entries != stored.get(prefix):
            rows.append({"prefix": prefix, "entries": entries})
    if rows:
        _update_cve_records(session, page)
        statement = insert(NvdBlockRow)
        session.execute(
            statement.on_conflict_do_update(
                index_elements=[NvdBlockRow.prefix], set_={"entries": statement.excluded.entries}
            ),
            rows,
        )


def _update_cve_records(session: Session, page: nvd.Page) -> None:
    analyses = {analysis.cve_id: analysis for analysis in page.analyses}
    read = ("cve_id", "rejected", "issuer", "scores", "weaknesses", *FILTER_COLUMNS)
    records = session.execute(
        select(*(getattr(CveRecordRow, name) for name in read)).where(CveRecordRow.cve_id.in_(analyses))
    ).mappings()
    changes = []
    for record in records:
        new = filter_columns(dict(record), analyses[record["cve_id"]])
        if any(record[name] != value for name, value in new.items()):
            changes.append({"cve_id": record["cve_id"], **new})
    if changes:
        session.execute(update(CveRecordRow), changes)
