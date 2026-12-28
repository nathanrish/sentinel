"""Database engine, sessions and the declarative base."""

from typing import Any

from pydantic import SecretStr
from sqlalchemy import Connection, Engine, MetaData, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

from sentinel.platform.config import Settings

SessionFactory = sessionmaker[Session]

READER_ROLE = "sentinel_reader"
# In a model's `__table_args__`: nothing is lost if every row goes, so backups leave them out.
REBUILT: dict[str, Any] = {"info": {"rebuilt": True}}
# Two migrations at once may both try to create the role, which belongs to the whole server.
_CREATE_READER_ROLE = f"""
DO $$ BEGIN
    CREATE ROLE {READER_ROLE} NOLOGIN;
EXCEPTION WHEN duplicate_object OR unique_violation THEN NULL;
END $$
"""


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


def build_engine(settings: Settings) -> Engine:
    """The database in use: the new one while SENTINEL moves to another server."""
    return engine_for(settings.new_database_url or settings.database_url, settings)


def engine_for(url: SecretStr, settings: Settings) -> Engine:
    return create_engine(
        url.get_secret_value(),
        # None is SQLAlchemy's default pool.
        poolclass=None if settings.keep_connections else NullPool,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 5, "options": "-c timezone=UTC -c statement_timeout=30000"},
    )


def build_session_factory(engine: Engine) -> SessionFactory:
    return sessionmaker(engine, expire_on_commit=False)


def grant_reader_role(connection: Connection) -> None:
    """Let the reader role read every table. Creates the role where this user may do so."""
    if connection.scalar(text("SELECT rolcreaterole OR rolsuper FROM pg_roles WHERE rolname = current_user")):
        connection.execute(text(_CREATE_READER_ROLE))
    if connection.scalar(text("SELECT 1 FROM pg_roles WHERE rolname = :role"), {"role": READER_ROLE}):
        schema = connection.dialect.identifier_preparer.quote(
            connection.scalars(text("SELECT current_schema()")).one()
        )
        connection.execute(text(f"GRANT USAGE ON SCHEMA {schema} TO {READER_ROLE}"))
        connection.execute(text(f"GRANT SELECT ON ALL TABLES IN SCHEMA {schema} TO {READER_ROLE}"))


def restrict_to_reader_role(engine: Engine) -> None:
    """Run every transaction with the rights of the reader role only."""

    @event.listens_for(engine, "begin")
    def _set_role(connection: Connection) -> None:
        # For this transaction only, so that a connection pool cannot hand the role to a collector.
        connection.exec_driver_sql(f"SET LOCAL ROLE {READER_ROLE}")
