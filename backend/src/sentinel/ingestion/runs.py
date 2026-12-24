"""Records each collection attempt and lets only one process collect a source at a time."""

import logging
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Protocol
from uuid import UUID

from sqlalchemy import Engine, func, select, update
from sqlalchemy.dialects.postgresql import insert

from sentinel.ingestion.domain import CollectionError
from sentinel.platform.db import SessionFactory, build_session_factory
from sentinel.platform.logging import log_context
from sentinel.provenance.domain import RunStatus
from sentinel.provenance.models import Source, SourceRun

logger = logging.getLogger(__name__)


def utc_now() -> datetime:
    return datetime.now(UTC)


class CollectionResult(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"


class SourceInfo(Protocol):
    @property
    def id(self) -> str: ...
    @property
    def name(self) -> str: ...
    @property
    def homepage_url(self) -> str: ...
    @property
    def licence(self) -> str: ...


class RunRecorder:
    def __init__(self, engine: Engine, clock: Callable[[], datetime] = utc_now) -> None:
        self._engine = engine
        self._sessions: SessionFactory = build_session_factory(engine)
        self._clock = clock

    def record(self, source: SourceInfo, collect: Callable[[UUID], None]) -> CollectionResult:
        """Run a collection, which must mark its run as succeeded, and record how it ended if it fails."""
        with self._exclusive(source.id) as acquired:
            if not acquired:
                logger.info("collection already in progress", extra={"source": source.id})
                return CollectionResult.SKIPPED
            run_id = self._start(source)
            started = time.perf_counter()
            result = CollectionResult.FAILED
            with log_context(run_id=str(run_id)):
                try:
                    collect(run_id)
                    result = CollectionResult.SUCCEEDED
                except CollectionError as error:
                    self._fail(run_id, error.code, str(error))
                    logger.warning(
                        "collection failed",
                        extra={"source": source.id, "code": error.code, "reason": str(error)},
                    )
                except Exception:
                    self._fail(run_id, "internal_error", "The collection stopped on an unexpected error.")
                    raise
                finally:
                    seconds = round(time.perf_counter() - started, 1)
                    logger.info(
                        "collection ended",
                        extra={"source": source.id, "result": result, "duration_s": seconds},
                    )
            return result

    def _start(self, source: SourceInfo) -> UUID:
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
        self.update(
            run_id,
            status=RunStatus.FAILED,
            finished_at=self._clock(),
            error_code=code,
            error_summary=summary,
        )

    def update(self, run_id: UUID, **values: Any) -> None:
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
