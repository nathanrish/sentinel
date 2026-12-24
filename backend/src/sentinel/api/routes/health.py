"""Process and dependency health."""

import logging
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from sentinel.api.dependencies import SessionDep
from sentinel.api.errors import Problem

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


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
