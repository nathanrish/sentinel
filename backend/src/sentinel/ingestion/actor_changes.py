"""Stores what a list of threat actors says about their names (ADR-027)."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from sentinel.ingestion.domain import ChangeCounts, ParsedPayload
from sentinel.ingestion.statement_changes import apply_statements
from sentinel.intelligence.domain import ActorRecord
from sentinel.intelligence.models import ActorRecordRow
from sentinel.intelligence.naming import fold
from sentinel.provenance.domain import Classification
from sentinel.provenance.models import SourceRun


def apply_actors(
    session: Session, run: SourceRun, observed_at: datetime, file: ParsedPayload[ActorRecord]
) -> ChangeCounts:
    rows = session.scalars(
        select(ActorRecordRow).where(ActorRecordRow.source_id == run.source_id, ActorRecordRow.known_at(None))
    )

    def build(key: str, actor: ActorRecord, raw_record_id: int) -> ActorRecordRow:
        return ActorRecordRow(
            source_id=run.source_id,
            classification=Classification.SOURCE_CLAIM,
            key=key,
            name=actor.name,
            aliases=list(actor.aliases),
            name_keys=sorted({fold(name) for name in (actor.name, *actor.aliases)}),
            report_urls=list(actor.report_urls),
            raw_record_id=raw_record_id,
            observed_at=observed_at,
        )

    return apply_statements(
        session,
        run,
        observed_at,
        file,
        current={row.key: row for row in rows},
        says_the_same=lambda row, actor: (
            (row.name, tuple(row.aliases), tuple(row.report_urls))
            == (actor.name, actor.aliases, actor.report_urls)
        ),
        build=build,
    )
