import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url

from sentinel.api.app import create_app
from sentinel.platform.config import Settings
from sentinel.platform.db import Base, SessionFactory, build_engine, build_session_factory

BACKEND = Path(__file__).parents[1]
ADMIN_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://sentinel:sentinel@localhost:5432/postgres"
)


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    """An empty database, dropped afterwards."""
    name = f"sentinel_test_{os.getpid()}"
    admin = create_engine(ADMIN_URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"CREATE DATABASE {name}"))
    yield make_url(ADMIN_URL).set(database=name).render_as_string(hide_password=False)
    with admin.connect() as connection:
        connection.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
    admin.dispose()


@pytest.fixture(scope="session")
def alembic_config(database_url: str) -> Iterator[Config]:
    previous = os.environ.get("SENTINEL_DATABASE_URL")
    os.environ["SENTINEL_DATABASE_URL"] = database_url
    yield Config(BACKEND / "alembic.ini")
    if previous is None:
        del os.environ["SENTINEL_DATABASE_URL"]
    else:
        os.environ["SENTINEL_DATABASE_URL"] = previous


@pytest.fixture(scope="session")
def migrated_engine(database_url: str, alembic_config: Config) -> Iterator[Engine]:
    command.upgrade(alembic_config, "head")
    engine = build_engine(Settings(database_url=database_url))
    yield engine
    engine.dispose()


@pytest.fixture
def engine(migrated_engine: Engine) -> Engine:
    """The migrated database with every table empty."""
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with migrated_engine.begin() as connection:
        # Turns off the append-only triggers for this transaction only.
        connection.execute(text("SET LOCAL session_replication_role = replica"))
        connection.execute(text(f"TRUNCATE {tables}"))
    return migrated_engine


@pytest.fixture
def session_factory(engine: Engine) -> SessionFactory:
    return build_session_factory(engine)


@pytest.fixture
def settings(database_url: str, tmp_path: Path) -> Settings:
    return Settings(
        database_url=database_url,
        api_uses_reader_role=True,
        snapshot_dir=tmp_path / "snapshots",
        heartbeat_file=tmp_path / "heartbeat",
    )


@pytest.fixture
def client(engine: Engine, settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings), raise_server_exceptions=False) as test_client:
        yield test_client
