"""Read access to sources, runs and evidence."""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from sentinel.provenance.domain import RunStatus
from sentinel.provenance.models import Entity, Event, Evidence, RawRecord, Source, SourceRun


@dataclass(frozen=True, slots=True)
class SourceState:
    source: Source
    last_success: SourceRun | None
    last_finished: SourceRun | None


@dataclass(frozen=True, slots=True)
class EvidenceItem:
    event_type: str
    event_time: datetime | None
    observed_at: datetime
    classification: str
    source_name: str
    source_url: str
    retrieved_at: datetime
    content_sha256: str


def list_source_states(session: Session) -> list[SourceState]:
    return [
        SourceState(
            source=source,
            last_success=_latest_run(session, source.id, (RunStatus.SUCCEEDED,)),
            last_finished=_latest_run(session, source.id, (RunStatus.SUCCEEDED, RunStatus.FAILED)),
        )
        for source in session.scalars(select(Source).order_by(Source.name))
    ]


def _latest_run(session: Session, source_id: str, statuses: tuple[RunStatus, ...]) -> SourceRun | None:
    return session.scalar(
        select(SourceRun)
        .where(SourceRun.source_id == source_id, SourceRun.status.in_(statuses))
        .order_by(SourceRun.started_at.desc())
        .limit(1)
    )


def source_exists(session: Session, source_id: str) -> bool:
    return session.get(Source, source_id) is not None


def list_runs(session: Session, source_id: str, limit: int) -> list[SourceRun]:
    return list(
        session.scalars(
            select(SourceRun)
            .where(SourceRun.source_id == source_id)
            .order_by(SourceRun.started_at.desc())
            .limit(limit)
        )
    )


def list_evidence(session: Session, entity_type: str, key: str) -> list[EvidenceItem]:
    """Everything known about an entity, newest first."""
    rows = session.execute(
        select(
            Event.event_type,
            Event.event_time,
            Event.observed_at,
            Event.classification,
            Source.name,
            Evidence.source_url,
            RawRecord.retrieved_at,
            RawRecord.content_sha256,
        )
        .join(Entity, Entity.id == Event.entity_id)
        .join(Evidence, Evidence.event_id == Event.id)
        .join(RawRecord, RawRecord.id == Evidence.raw_record_id)
        .join(Source, Source.id == RawRecord.source_id)
        .where(Entity.entity_type == entity_type, Entity.key == key)
        .order_by(Event.observed_at.desc(), Evidence.id.desc())
    )
    return [EvidenceItem(*row) for row in rows]


def _complete_runs(source_id: str) -> Select[SourceRun]:
    """Successful runs that accepted every record, so that counts drawn from them miss nothing."""
    return select(SourceRun).where(
        SourceRun.source_id == source_id,
        SourceRun.status == RunStatus.SUCCEEDED,
        SourceRun.records_rejected == 0,
    )


def latest_complete_run(session: Session, source_id: str) -> SourceRun | None:
    return session.scalar(_complete_runs(source_id).order_by(SourceRun.started_at.desc()).limit(1))


def first_complete_run_since(session: Session, source_id: str, moment: datetime) -> SourceRun | None:
    return session.scalar(
        _complete_runs(source_id)
        .where(SourceRun.started_at >= moment)
        .order_by(SourceRun.started_at)
        .limit(1)
    )
