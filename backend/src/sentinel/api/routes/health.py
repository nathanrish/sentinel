"""Process and dependency health."""

import logging
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from sentinel.api.dependencies import SessionDep, SettingsDep
from sentinel.api.errors import Problem
from sentinel.provenance.domain import AlertCondition
from sentinel.provenance.queries import list_alerts

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


class OperatorAlert(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    # The ID of a source, or "backup".
    subject: str
    condition: AlertCondition
    last_success_at: datetime | None
    error_summary: str | None


class Health(BaseModel):
    status: Literal["ok"] = "ok"


@router.get("/health")
def get_health() -> Health:
    """Say that the process is running. Does not use the database."""
    return Health()


@router.get("/ready", responses={503: {"model": Problem}})
def get_ready(session: SessionDep) -> Health:
    """Say whether the database is reachable and migrated."""
    try:
        session.execute(text("SELECT version_num FROM alembic_version"))
    except SQLAlchemyError as error:
        logger.warning("database not ready", extra={"error": type(error).__name__})
        raise HTTPException(503, "The database is not ready.") from error
    return Health()


@router.get("/alerts")
def get_alerts(session: SessionDep, settings: SettingsDep) -> list[OperatorAlert]:
    """List the sources and backups that are out of date or failing. An empty list means that all is well."""
    alerts = list_alerts(session, settings.kev_stale_after, datetime.now(UTC), settings.backup_alert_after)
    return [OperatorAlert.model_validate(alert) for alert in alerts]
