"""Alembic environment. The database URL comes from SENTINEL_DATABASE_URL."""

from alembic import context

import sentinel.forecasting.models
import sentinel.intelligence.models
import sentinel.intelligence.overview
import sentinel.provenance.models  # noqa: F401
from sentinel.platform.config import Settings
from sentinel.platform.db import Base, build_engine

engine = build_engine(Settings())
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
