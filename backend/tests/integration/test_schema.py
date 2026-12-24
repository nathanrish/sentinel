from datetime import UTC, datetime
from typing import Any

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from sentinel.platform.db import Base, SessionFactory
from sentinel.provenance.models import (
    Entity,
    Event,
    Evidence,
    RawRecord,
    Source,
    SourceRun,
)

NOW = datetime(2026, 12, 24, tzinfo=UTC)


def add_event(session: Session, **overrides: Any) -> tuple[Event, RawRecord]:
    session.add(Source(id="kev", name="KEV", homepage_url="https://example.test", licence="CC0-1.0"))
    session.flush()
    run = SourceRun(source_id="kev", started_at=NOW)
    entity = Entity(entity_type="cve", key="CVE-2026-0001")
    session.add_all([run, entity])
    session.flush()
    raw = RawRecord(
        source_id="kev",
        record_id="CVE-2026-0001",
        content_sha256="a" * 64,
        payload={},
        first_run_id=run.id,
        retrieved_at=NOW,
    )
    values = {"event_type": "kev_listed", "observed_at": NOW, "classification": "observed"} | overrides
    event = Event(entity_id=entity.id, **values)
    session.add_all([raw, event])
    session.flush()
    session.add(Evidence(event_id=event.id, raw_record_id=raw.id, run_id=run.id, source_url="https://e.test"))
    session.flush()
    return event, raw


@pytest.mark.case("S0-03.1")
def test_migrations_run_up_down_and_up(migrated_engine: Engine, alembic_config: Config) -> None:
    command.downgrade(alembic_config, "base")
    with migrated_engine.connect() as connection:
        left = connection.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")).all()
    assert left == ["alembic_version"]
    command.upgrade(alembic_config, "head")


@pytest.mark.case("S0-03.2")
def test_migrations_match_the_models(migrated_engine: Engine) -> None:
    with migrated_engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []


@pytest.mark.case("S0-03.3")
def test_duplicate_raw_record_is_rejected(session_factory: SessionFactory) -> None:
    with session_factory() as session:
        _, raw = add_event(session)
        copy = RawRecord(
            source_id=raw.source_id,
            record_id=raw.record_id,
            content_sha256=raw.content_sha256,
            payload={},
            first_run_id=raw.first_run_id,
            retrieved_at=NOW,
        )
        session.add(copy)
        with pytest.raises(IntegrityError, match="uq_raw_records"):
            session.flush()


@pytest.mark.case("S0-03.4")
@pytest.mark.parametrize("classification", [None, "certain"])
def test_event_needs_a_known_classification(
    session_factory: SessionFactory, classification: str | None
) -> None:
    with session_factory() as session, pytest.raises(IntegrityError, match="classification"):
        add_event(session, classification=classification)


@pytest.mark.case("S0-03.5")
def test_evidence_needs_an_existing_raw_record(session_factory: SessionFactory) -> None:
    with session_factory() as session:
        event, raw = add_event(session)
        session.add(
            Evidence(
                event_id=event.id, raw_record_id=-1, run_id=raw.first_run_id, source_url="https://e.test"
            )
        )
        with pytest.raises(IntegrityError, match="fk_evidence_raw_record_id"):
            session.flush()


@pytest.mark.case("S0-03.6")
@pytest.mark.parametrize(
    ("table", "column"),
    [("raw_records", "record_id"), ("events", "event_type"), ("evidence", "source_url")],
)
@pytest.mark.parametrize("statement", ["UPDATE {} SET {} = 'x'", "DELETE FROM {}", "TRUNCATE {} CASCADE"])
def test_stored_facts_cannot_change(
    session_factory: SessionFactory, table: str, column: str, statement: str
) -> None:
    with session_factory() as session:
        add_event(session)
        with pytest.raises(DBAPIError, match="append-only"):
            session.execute(text(statement.format(table, column)))
