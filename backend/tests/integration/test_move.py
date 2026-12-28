from collections.abc import Iterator
from datetime import timedelta

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect, select, text
from sqlalchemy.exc import DBAPIError
from tests.integration.conftest import Kev, SignIn, row_hashes
from tests.kev_data import catalogue, entries

from sentinel.accounts.domain import Role
from sentinel.accounts.models import Account
from sentinel.ingestion.service import CollectionResult, CollectionService, kev_source
from sentinel.platform import move
from sentinel.platform.config import Settings, get_settings
from sentinel.platform.db import Base, build_engine
from sentinel.platform.move import MoveError, move_database
from sentinel.worker.cli import main


@pytest.fixture
def new(
    engine: Engine, alembic_config: Config, empty_url: str, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Engine]:
    """Another database with SENTINEL's tables, which the settings name as the new one."""
    monkeypatch.setenv("SENTINEL_NEW_DATABASE_URL", empty_url)
    get_settings.cache_clear()
    command.upgrade(alembic_config, "head")
    new = build_engine(Settings())
    yield new
    new.dispose()
    get_settings.cache_clear()


@pytest.fixture
def filled(engine: Engine, kev: Kev, sign_in: SignIn) -> Engine:
    kev.collect(catalogue(entries(5)))
    sign_in(Role.ANALYST)
    return engine


@pytest.mark.case("S6-07.1")
def test_everything_arrives_and_the_new_database_goes_on(
    filled: Engine, new: Engine, kev: Kev, capsys: pytest.CaptureFixture[str]
) -> None:
    before = row_hashes(filled)
    assert before["events"][0] > 0
    assert before["accounts"][0] == 1
    assert main(["move-database"]) == 0
    assert "Everything is in the new database." in capsys.readouterr().out
    assert row_hashes(new) == before
    with pytest.raises(DBAPIError, match="append-only"), new.begin() as connection:
        connection.execute(text("DELETE FROM events"))
    # New rows take the next numbers.
    changed = entries(6)
    changed[0]["knownRansomwareCampaignUse"] = "Known"
    changed[0]["shortDescription"] = "Another description."
    service = CollectionService(new, kev.fetcher, kev.snapshots, clock=lambda: kev.now + timedelta(hours=1))
    kev.fetcher.payload = catalogue(changed)
    assert service.collect(kev_source("https://source.test/kev.json")) is CollectionResult.SUCCEEDED
    assert row_hashes(new)["events"][0] > before["events"][0]


@pytest.mark.case("S6-07.2")
def test_a_copy_that_differs_leaves_nothing_behind(
    filled: Engine, new: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    real, last = move._copy, "listing_scores"

    def stop_at_the_last(old: object, target: object, table: str, columns: list[str]) -> None:
        if table == last:
            raise ConnectionError("The connection was lost.")
        real(old, target, table, columns)  # type: ignore[arg-type]

    monkeypatch.setattr(move, "_copy", stop_at_the_last)
    with pytest.raises(ConnectionError):
        move_database(filled, new)
    assert {rows for rows, _ in row_hashes(new).values()} == {0}

    monkeypatch.setattr(move, "_copy", lambda *_: None)
    with pytest.raises(MoveError, match="differs"):
        move_database(filled, new)
    monkeypatch.setattr(move, "_copy", real)
    assert move_database(filled, new)


@pytest.mark.case("S6-07.3")
def test_later_runs_leave_the_new_database_alone(filled: Engine, new: Engine) -> None:
    assert move_database(filled, new)
    with new.begin() as connection:
        connection.execute(text("DELETE FROM kev_entries"))
    assert not move_database(filled, new)
    assert row_hashes(new)["kev_entries"][0] == 0


@pytest.mark.case("S6-07.4")
def test_a_database_with_other_data_is_refused(filled: Engine, new: Engine) -> None:
    with filled.connect() as connection:
        account = connection.execute(select(Account.__table__)).mappings().one()
    with new.begin() as connection:
        connection.execute(Account.__table__.insert().values(**account))
    with pytest.raises(MoveError, match="accounts has rows"):
        move_database(filled, new)


@pytest.mark.case("S6-07.5")
def test_without_a_new_database_nothing_happens(
    engine: Engine, alembic_config: Config, capsys: pytest.CaptureFixture[str]
) -> None:
    get_settings.cache_clear()
    assert main(["move-database"]) == 0
    assert "There is no new database." in capsys.readouterr().out


def test_every_table_is_copied(engine: Engine) -> None:
    with engine.connect() as connection:
        assert set(move._tables(connection)) == {table.name for table in Base.metadata.sorted_tables}
        assert "alembic_version" in inspect(connection).get_table_names()
