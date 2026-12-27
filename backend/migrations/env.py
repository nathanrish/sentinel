"""Alembic environment. The database URL comes from SENTINEL_DATABASE_URL."""

from alembic import context

import sentinel.accounts.models
import sentinel.forecasting.models
import sentinel.forecasting.registry
import sentinel.intelligence.link_reviews
import sentinel.intelligence.models
import sentinel.intelligence.overview
import sentinel.lab.experiments
import sentinel.provenance.models
import sentinel.quantum.store
import sentinel.scenarios.store  # noqa: F401
from sentinel.platform.config import Settings
from sentinel.platform.db import Base, build_engine, grant_reader_role

engine = build_engine(Settings())
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
        grant_reader_role(connection)
engine.dispose()
