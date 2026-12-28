"""Collects the CVE List: the whole archive first, then only what changed (ADR-018)."""

import hashlib
import logging
from collections.abc import Callable, Collection, Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, astuple, dataclass
from datetime import UTC, date, datetime, time, timedelta
from itertools import batched
from typing import Any
from uuid import UUID

from sqlalchemy import Engine, and_, false, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from sentinel.ingestion.adapters import cve_list
from sentinel.ingestion.cve_filters import filter_columns, stored_analyses
from sentinel.ingestion.domain import ChangeCounts, NotFoundError
from sentinel.ingestion.fetching import Fetcher
from sentinel.ingestion.runs import CollectionResult, RunRecorder, utc_now
from sentinel.ingestion.storage import require_space
from sentinel.intelligence.domain import CveRecord
from sentinel.intelligence.models import CveRecordRow, KevEntryRow
from sentinel.platform.db import build_session_factory
from sentinel.provenance.domain import RunStatus
from sentinel.provenance.models import SourceRun

logger = logging.getLogger(__name__)

# More changes than this are quicker to read from the archive.
MAX_SINGLE_FETCHES = 15_000
_PARALLEL_FETCHES = 16
_BATCH_SIZE = 1000
# Reads a little of the log again, because its host may serve a record slightly later than the log.
_OVERLAP = timedelta(hours=1)
_NAME_LENGTH = 160
_PRODUCTS_LENGTH = 500


@dataclass(frozen=True, slots=True)
class CveListOptions:
    detail_window: timedelta | None = None
    database_limit_mb: int | None = None


@dataclass(frozen=True, slots=True)
class _CveListSource:
    id: str = cve_list.SOURCE_ID
    name: str = cve_list.SOURCE_NAME
    homepage_url: str = cve_list.HOMEPAGE_URL
    licence: str = cve_list.LICENCE


@dataclass(slots=True)
class _Progress:
    """What one run has seen so far."""

    seen: int = 0
    added: int = 0
    changed: int = 0
    rejected: int = 0


class CveCollector:
    def __init__(
        self,
        engine: Engine,
        fetcher: Fetcher,
        options: CveListOptions,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._runs = RunRecorder(engine, clock)
        self._sessions = build_session_factory(engine)
        self._fetcher = fetcher
        self._options = options
        self._clock = clock

    def collect(self) -> CollectionResult:
        return self._runs.record(_CveListSource(), self._run)

    def _run(self, run_id: UUID) -> None:
        require_space(self._sessions, self._options.database_limit_mb)
        self._remove_old_detail()
        progress = _Progress()
        since = self._last_position()
        changes = None
        if since is not None:
            log = self._fetcher.fetch(cve_list.CHANGE_LOG_URL)
            changes = cve_list.parse_change_log(log, since - _OVERLAP)
        if changes is None or len(changes.cve_ids) > MAX_SINGLE_FETCHES:
            position = self._load_archive(progress)
            version = f"archive of {position:%Y-%m-%d}"
        else:
            position = changes.newest
            version = f"changes to {position:%Y-%m-%d %H:%M}"
            cve_ids = changes.cve_ids | self._kev_without_detail()
            self._store(self._fetch_records(cve_ids, progress), progress, cve_ids)

        self._runs.update(
            run_id,
            status=RunStatus.SUCCEEDED,
            finished_at=self._clock(),
            retrieved_at=self._clock(),
            source_version=version,
            source_released_at=position,
            records_seen=progress.seen,
            records_added=progress.added,
            records_changed=progress.changed,
            records_removed=0,
            records_rejected=progress.rejected,
        )
        logger.info("collection succeeded", extra={"source": cve_list.SOURCE_ID, **asdict(progress)})

    def _last_position(self) -> datetime | None:
        """How far the last successful run got. None before the first archive is complete."""
        with self._sessions() as session:
            # A restored backup knows the runs but has none of the records.
            if session.scalar(select(CveRecordRow.cve_id).limit(1)) is None:
                return None
            return session.scalar(
                select(func.max(SourceRun.source_released_at)).where(
                    SourceRun.source_id == cve_list.SOURCE_ID, SourceRun.status == RunStatus.SUCCEEDED
                )
            )

    def _load_archive(self, progress: _Progress) -> datetime:
        day = self._clock().astimezone(UTC).date()
        try:
            self._store_archive(day, progress)
        except NotFoundError:
            # Today's archive appears some time after midnight.
            day -= timedelta(days=1)
            self._store_archive(day, progress)
        return datetime.combine(day, time(), UTC)

    def _store_archive(self, day: date, progress: _Progress) -> None:
        self._store(cve_list.read_archive(self._fetcher.stream(cve_list.archive_url(day))), progress)

    def _fetch_records(self, cve_ids: Iterable[str], progress: _Progress) -> Iterator[bytes]:
        def fetch(cve_id: str) -> bytes | None:
            try:
                return self._fetcher.fetch(cve_list.record_url(cve_id))
            except NotFoundError:
                return None

        with ThreadPoolExecutor(_PARALLEL_FETCHES) as pool:
            for group in batched(sorted(cve_ids), _BATCH_SIZE, strict=False):
                for cve_id, content in zip(group, pool.map(fetch, group), strict=True):
                    if content is None:
                        self._reject(progress, cve_id, "listed as changed but not found")
                    else:
                        yield content

    @staticmethod
    def _reject(progress: _Progress, record_id: str | None, reason: str) -> None:
        progress.rejected += 1
        logger.warning(
            "record rejected", extra={"source": cve_list.SOURCE_ID, "record_id": record_id, "reason": reason}
        )

    def _store(
        self, contents: Iterable[bytes], progress: _Progress, cve_ids: Collection[str] | None = None
    ) -> None:
        """Save what is new. Each batch is committed, so an interrupted load continues where it stopped.

        `cve_ids` names the CVEs in `contents`, where they are known, so that only their hashes are read.
        """
        window = self._options.detail_window
        cutoff = None if window is None else self._clock() - window
        in_kev = select(KevEntryRow).where(KevEntryRow.cve_id == CveRecordRow.cve_id.collate("C")).exists()
        # Missing text is right only for a CVE that is outside both the window and KEV.
        old = false() if cutoff is None else and_(CveRecordRow.published_at < cutoff, ~in_kev)
        complete = or_(CveRecordRow.details.is_not(None), old)
        with self._sessions() as session:
            stored = select(CveRecordRow.content_sha256).where(complete)
            if cve_ids is not None:
                stored = stored.where(CveRecordRow.cve_id.in_(cve_ids))
            known = set(session.scalars(stored))
            exploited = frozenset(session.scalars(select(KevEntryRow.cve_id)))

        def rows() -> Iterator[dict[str, Any]]:
            for content in contents:
                progress.seen += 1
                digest = hashlib.sha256(content).digest()
                if digest in known:
                    continue
                try:
                    record = cve_list.parse_record(content)
                except ValueError as error:
                    self._reject(progress, None, f"{error} (SHA-256 {digest.hex()})")
                    continue
                recent = cutoff is None or record.published_at is None or record.published_at >= cutoff
                yield _row(record, digest, self._clock(), detailed=recent or record.cve_id in exploited)

        for batch in batched(rows(), _BATCH_SIZE, strict=False):
            require_space(self._sessions, self._options.database_limit_mb)
            with self._sessions.begin() as session:
                analyses = stored_analyses(session, (row["cve_id"] for row in batch))
                for row in batch:
                    row.update(filter_columns(row, analyses.get(row["cve_id"])))
                counts = _save(session, batch)
            progress.added += counts.added
            progress.changed += counts.changed

    def _kev_without_detail(self) -> frozenset[str]:
        """KEV entries whose record is missing, or was stored before CISA listed it."""
        with self._sessions() as session:
            return frozenset(
                session.scalars(
                    select(KevEntryRow.cve_id)
                    .outerjoin(CveRecordRow, CveRecordRow.cve_id.collate("C") == KevEntryRow.cve_id)
                    .where(CveRecordRow.details.is_(None))
                )
            )

    def _remove_old_detail(self) -> None:
        if self._options.detail_window is None:
            return
        with self._sessions.begin() as session:
            session.execute(
                update(CveRecordRow)
                .where(
                    CveRecordRow.published_at < self._clock() - self._options.detail_window,
                    CveRecordRow.details.is_not(None),
                    ~select(KevEntryRow)
                    .where(KevEntryRow.cve_id == CveRecordRow.cve_id.collate("C"))
                    .exists(),
                )
                .values(description=None, details=None)
                .execution_options(synchronize_session=False)
            )


def _row(record: CveRecord, digest: bytes, retrieved_at: datetime, detailed: bool) -> dict[str, Any]:
    return {
        "cve_id": record.cve_id,
        "rejected": record.rejected,
        "issuer": record.issuer,
        "name": (record.title or _shorten(record.description)).strip(),
        "products": _products(record),
        "published_at": record.published_at,
        "updated_at": record.updated_at,
        "scores": [astuple(score) for score in record.scores],
        "weaknesses": [astuple(weakness) for weakness in record.weaknesses],
        "description": record.description if detailed else None,
        "details": {"affected": record.affected, "references": record.references} if detailed else None,
        "content_sha256": digest,
        "retrieved_at": retrieved_at,
    }


def _shorten(text: str) -> str:
    line = " ".join(text[: 2 * _NAME_LENGTH].split())
    if len(line) <= _NAME_LENGTH:
        return line
    return line[:_NAME_LENGTH].rsplit(" ", 1)[0] + "…"


def _products(record: CveRecord) -> str:
    names = dict.fromkeys(
        " ".join(
            part for key in ("vendor", "product", "package") if (part := item.get(key)) and part != "n/a"
        )
        for item in record.affected
    )
    return "; ".join(name for name in names if name)[:_PRODUCTS_LENGTH]


def _save(session: Session, rows: Iterable[dict[str, Any]]) -> ChangeCounts:
    # A record can appear twice in one batch only if the source repeats it. The last one counts.
    batch = {row["cve_id"]: row for row in rows}
    existing = set(session.scalars(select(CveRecordRow.cve_id).where(CveRecordRow.cve_id.in_(batch))))
    statement = insert(CveRecordRow)
    replaced = {name: statement.excluded[name] for name in next(iter(batch.values())) if name != "cve_id"}
    session.execute(
        statement.on_conflict_do_update(
            index_elements=[CveRecordRow.cve_id],
            set_=replaced,
            # An archive may be older than a change that is already stored.
            where=statement.excluded.updated_at >= CveRecordRow.updated_at,
        ),
        list(batch.values()),
    )
    return ChangeCounts(added=len(batch) - len(existing), changed=len(existing))
