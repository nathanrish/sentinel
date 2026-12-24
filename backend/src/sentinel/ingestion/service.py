"""Runs one collection from fetch to stored facts."""

import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from sqlalchemy import Engine, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from sentinel.ingestion.adapters import kev
from sentinel.ingestion.domain import (
    ChangeCounts,
    CollectionError,
    OutdatedPayloadError,
    ParsedPayload,
)
from sentinel.ingestion.fetching import Fetcher
from sentinel.ingestion.kev_changes import apply_kev_catalogue
from sentinel.platform.db import SessionFactory, build_session_factory
from sentinel.provenance.domain import RunStatus
from sentinel.provenance.models import Source, SourceRun
from sentinel.provenance.snapshots import SnapshotStore

logger = logging.getLogger(__name__)


def _now() -> datetime:
    return datetime.now(UTC)


class CollectionResult(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass(frozen=True, slots=True)
class SourceDefinition[T]:
    """Everything the pipeline needs to know about one source."""

    id: str
    name: str
    homepage_url: str
    licence: str
    url: str
    parse: Callable[[bytes], ParsedPayload[T]]
    apply: Callable[[Session, SourceRun, datetime, ParsedPayload[T]], ChangeCounts]


def kev_source(url: str) -> SourceDefinition[Any]:
    return SourceDefinition(
        id=kev.SOURCE_ID,
        name=kev.SOURCE_NAME,
        homepage_url=kev.HOMEPAGE_URL,
        licence=kev.LICENCE,
        url=url,
        parse=kev.parse_kev,
        apply=apply_kev_catalogue,
    )


class CollectionService:
    def __init__(
        self,
        engine: Engine,
        fetcher: Fetcher,
        snapshots: SnapshotStore,
        clock: Callable[[], datetime] = _now,
    ) -> None:
        self._engine = engine
        self._sessions: SessionFactory = build_session_factory(engine)
        self._fetcher = fetcher
        self._snapshots = snapshots
        self._clock = clock

    def collect(self, source: SourceDefinition[Any]) -> CollectionResult:
        with self._exclusive(source.id) as acquired:
            if not acquired:
                logger.info("collection already in progress", extra={"source": source.id})
                return CollectionResult.SKIPPED
            run_id = self._start(source)
            try:
                self._run(source, run_id)
            except CollectionError as error:
                self._fail(run_id, error.code, str(error))
                logger.warning(
                    "collection failed",
                    extra={"source": source.id, "run_id": run_id, "code": error.code, "reason": str(error)},
                )
                return CollectionResult.FAILED
            except Exception:
                self._fail(run_id, "internal_error", "The collection stopped on an unexpected error.")
                raise
            return CollectionResult.SUCCEEDED

    def _run(self, source: SourceDefinition[Any], run_id: UUID) -> None:
        content = self._fetcher.fetch(source.url)
        retrieved_at = self._clock()
        # Kept before parsing, so that a payload that fails can be examined.
        digest = self._snapshots.put(content)
        self._update_run(run_id, retrieved_at=retrieved_at, snapshot_sha256=digest)

        payload = source.parse(content)
        for rejected in payload.rejected:
            logger.warning(
                "record rejected",
                extra={"source": source.id, "record_id": rejected.record_id, "reason": rejected.reason},
            )
        with self._sessions.begin() as session:
            self._require_not_outdated(session, source.id, payload)
            run = session.get_one(SourceRun, run_id)
            counts = source.apply(session, run, retrieved_at, payload)
            run.status = RunStatus.SUCCEEDED
            run.finished_at = self._clock()
            run.source_version = payload.version
            run.source_released_at = payload.released_at
            run.records_seen = len(payload.records) + len(payload.rejected)
            run.records_added = counts.added
            run.records_changed = counts.changed
            run.records_removed = counts.removed
            run.records_rejected = len(payload.rejected)
        logger.info(
            "collection succeeded",
            extra={
                "source": source.id,
                "run_id": run_id,
                "added": counts.added,
                "changed": counts.changed,
                "removed": counts.removed,
                "rejected": len(payload.rejected),
            },
        )

    @staticmethod
    def _require_not_outdated(session: Session, source_id: str, payload: ParsedPayload[Any]) -> None:
        latest = session.scalar(
            select(func.max(SourceRun.source_released_at)).where(
                SourceRun.source_id == source_id, SourceRun.status == RunStatus.SUCCEEDED
            )
        )
        if latest and payload.released_at < latest:
            raise OutdatedPayloadError(
                f"The payload was released on {payload.released_at:%Y-%m-%d %H:%M} UTC, "
                "before the one already collected."
            )

    def _start(self, source: SourceDefinition[Any]) -> UUID:
        details = {"name": source.name, "homepage_url": source.homepage_url, "licence": source.licence}
        with self._sessions.begin() as session:
            session.execute(
                insert(Source)
                .values(id=source.id, **details)
                .on_conflict_do_update(index_elements=[Source.id], set_=details)
            )
            # This process holds the lock, so a run still marked as running was cut off.
            session.execute(
                update(SourceRun)
                .where(SourceRun.source_id == source.id, SourceRun.status == RunStatus.RUNNING)
                .values(
                    status=RunStatus.FAILED,
                    finished_at=self._clock(),
                    error_code="interrupted",
                    error_summary="The collector stopped before it finished.",
                )
            )
            run = SourceRun(source_id=source.id, started_at=self._clock())
            session.add(run)
            session.flush()
            return run.id

    def _fail(self, run_id: UUID, code: str, summary: str) -> None:
        self._update_run(
            run_id,
            status=RunStatus.FAILED,
            finished_at=self._clock(),
            error_code=code,
            error_summary=summary,
        )

    def _update_run(self, run_id: UUID, **values: Any) -> None:
        with self._sessions.begin() as session:
            session.execute(update(SourceRun).where(SourceRun.id == run_id).values(**values))

    @contextmanager
    def _exclusive(self, source_id: str) -> Iterator[bool]:
        """Hold a database lock for the source, so that only one process collects it at a time."""
        key = func.hashtextextended(f"collect:{source_id}", 0)
        with self._engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            acquired = bool(connection.scalar(select(func.pg_try_advisory_lock(key))))
            try:
                yield acquired
            finally:
                if acquired:
                    connection.execute(select(func.pg_advisory_unlock(key)))
