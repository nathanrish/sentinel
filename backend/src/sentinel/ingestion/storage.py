"""Keeps the largest sources from filling the database."""

from sqlalchemy import func, select

from sentinel.ingestion.domain import StorageLimitError
from sentinel.platform.db import SessionFactory


def require_space(sessions: SessionFactory, limit_mb: int | None) -> None:
    """Fail if the database is above the limit. A full database would also stop KEV and its forecasts."""
    if limit_mb is None:
        return
    with sessions() as session:
        size = (session.scalar(select(func.pg_database_size(func.current_database()))) or 0) / 1024**2
    if size > limit_mb:
        raise StorageLimitError(
            f"The database holds {size:.0f} MB, above the limit of {limit_mb} MB set for this source."
        )
