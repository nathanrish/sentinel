"""Runs one collection from fetch to stored facts."""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from sentinel.ingestion.actor_changes import apply_actors
from sentinel.ingestion.adapters import ctid_mappings, kev, misp_actors, sslbl
from sentinel.ingestion.certificate_changes import apply_certificates
from sentinel.ingestion.domain import (
    ChangeCounts,
    CollectionError,
    OutdatedPayloadError,
    ParsedPayload,
)
from sentinel.ingestion.fetching import Fetcher
from sentinel.ingestion.kev_changes import apply_kev_catalogue
from sentinel.ingestion.mapping_changes import apply_mappings
from sentinel.ingestion.runs import CollectionResult, RunRecorder, utc_now
from sentinel.platform.db import SessionFactory, build_session_factory
from sentinel.provenance.domain import RunStatus
from sentinel.provenance.models import SourceRun
from sentinel.provenance.snapshots import SnapshotStore

logger = logging.getLogger(__name__)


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
    # False where the rows hold every field. Then only a payload that cannot be read is kept.
    keep_payloads: bool = True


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


def mappings_source(url: str) -> SourceDefinition[Any]:
    return SourceDefinition(
        id=ctid_mappings.SOURCE_ID,
        name=ctid_mappings.SOURCE_NAME,
        homepage_url=ctid_mappings.HOMEPAGE_URL,
        licence=ctid_mappings.LICENCE,
        url=url,
        parse=ctid_mappings.parse_mappings,
        apply=apply_mappings,
    )


def actors_source(url: str) -> SourceDefinition[Any]:
    return SourceDefinition(
        id=misp_actors.SOURCE_ID,
        name=misp_actors.SOURCE_NAME,
        homepage_url=misp_actors.HOMEPAGE_URL,
        licence=misp_actors.LICENCE,
        url=url,
        parse=misp_actors.parse_actors,
        apply=apply_actors,
    )


def certificates_source(url: str) -> SourceDefinition[Any]:
    return SourceDefinition(
        id=sslbl.SOURCE_ID,
        name=sslbl.SOURCE_NAME,
        homepage_url=sslbl.HOMEPAGE_URL,
        licence=sslbl.LICENCE,
        url=url,
        parse=sslbl.parse_certificates,
        apply=apply_certificates,
        keep_payloads=False,
    )


class CollectionService:
    def __init__(
        self,
        engine: Engine,
        fetcher: Fetcher,
        snapshots: SnapshotStore,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._runs = RunRecorder(engine, clock)
        self._sessions: SessionFactory = build_session_factory(engine)
        self._fetcher = fetcher
        self._snapshots = snapshots
        self._clock = clock

    def collect(self, source: SourceDefinition[Any]) -> CollectionResult:
        return self._runs.record(source, lambda run_id: self._run(source, run_id))

    def _run(self, source: SourceDefinition[Any], run_id: UUID) -> None:
        content = self._fetcher.fetch(source.url)
        retrieved_at = self._clock()
        self._runs.update(run_id, retrieved_at=retrieved_at)
        # Kept before parsing, so that a payload that fails can be examined.
        if source.keep_payloads:
            self._keep(run_id, content)
        try:
            payload = source.parse(content)
        except CollectionError:
            self._keep(run_id, content)
            raise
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

    def _keep(self, run_id: UUID, content: bytes) -> None:
        self._runs.update(run_id, snapshot_sha256=self._snapshots.put(content))

    @staticmethod
    def _require_not_outdated(session: Session, source_id: str, payload: ParsedPayload[Any]) -> None:
        latest = session.scalar(
            select(func.max(SourceRun.source_released_at)).where(
                SourceRun.source_id == source_id, SourceRun.status == RunStatus.SUCCEEDED
            )
        )
        if latest and payload.released_at and payload.released_at < latest:
            raise OutdatedPayloadError(
                f"The payload was released on {payload.released_at:%Y-%m-%d %H:%M} UTC, "
                "before the one already collected."
            )
