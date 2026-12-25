"""Stores what a file of mappings says about CVEs and techniques (ADR-024)."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from sentinel.ingestion.domain import ChangeCounts, ParsedPayload
from sentinel.ingestion.statement_changes import apply_statements
from sentinel.intelligence.domain import TechniqueClaim
from sentinel.intelligence.models import TechniqueClaimRow
from sentinel.provenance.domain import Classification
from sentinel.provenance.models import SourceRun


def apply_mappings(
    session: Session, run: SourceRun, observed_at: datetime, file: ParsedPayload[TechniqueClaim]
) -> ChangeCounts:
    rows = session.scalars(
        select(TechniqueClaimRow).where(
            TechniqueClaimRow.source_id == run.source_id, TechniqueClaimRow.known_at(None)
        )
    )

    def build(_: str, claim: TechniqueClaim, raw_record_id: int) -> TechniqueClaimRow:
        return TechniqueClaimRow(
            source_id=run.source_id,
            classification=Classification.SOURCE_CLAIM,
            cve_id=claim.cve_id,
            technique_id=claim.technique_id,
            type=claim.type,
            comment=claim.comment,
            report_urls=list(claim.report_urls),
            attack_version=claim.attack_version,
            raw_record_id=raw_record_id,
            observed_at=observed_at,
        )

    return apply_statements(
        session,
        run,
        observed_at,
        file,
        current={f"{row.cve_id} {row.type} {row.technique_id}": row for row in rows},
        says_the_same=lambda row, claim: (
            (row.comment, tuple(row.report_urls)) == (claim.comment, claim.report_urls)
        ),
        build=build,
    )
