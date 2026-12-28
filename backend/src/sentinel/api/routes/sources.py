"""Sources, their freshness and their collection runs."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict

from sentinel.api.caching import shared_cache
from sentinel.api.dependencies import SessionDep, SettingsDep
from sentinel.api.errors import Problem
from sentinel.provenance.domain import Freshness, RunStatus, freshness
from sentinel.provenance.queries import list_runs, list_source_states, source_exists

router = APIRouter(prefix="/sources", tags=["sources"], dependencies=[Depends(shared_cache())])


class Run(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: RunStatus
    started_at: datetime
    finished_at: datetime | None
    source_version: str | None
    records_seen: int | None
    records_added: int | None
    records_changed: int | None
    records_removed: int | None
    records_rejected: int | None
    error_code: str | None
    error_summary: str | None


class SourceStatus(BaseModel):
    id: str
    name: str
    homepage_url: str
    licence: str
    freshness: Freshness
    last_success_at: datetime | None
    source_version: str | None
    # The newest finished run, when it failed.
    last_failure: Run | None


@router.get("")
def get_sources(session: SessionDep, settings: SettingsDep) -> list[SourceStatus]:
    now = datetime.now(UTC)
    result = []
    for state in list_source_states(session):
        success, latest = state.last_success, state.last_finished
        last_success_at = success.finished_at if success else None
        result.append(
            SourceStatus(
                id=state.source.id,
                name=state.source.name,
                homepage_url=state.source.homepage_url,
                licence=state.source.licence,
                freshness=freshness(last_success_at, settings.kev_stale_after, now),
                last_success_at=last_success_at,
                source_version=success.source_version if success else None,
                last_failure=(
                    Run.model_validate(latest) if latest and latest.status == RunStatus.FAILED else None
                ),
            )
        )
    return result


@router.get("/{source_id}/runs", responses={404: {"model": Problem}})
def get_source_runs(
    session: SessionDep, source_id: str, limit: Annotated[int, Query(ge=1, le=100)] = 20
) -> list[Run]:
    if not source_exists(session, source_id):
        raise HTTPException(404, "This source does not exist.")
    return [Run.model_validate(run) for run in list_runs(session, source_id, limit)]
