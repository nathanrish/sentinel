import os
import subprocess
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from tests.conftest import ADMIN_URL
from tests.cve_data import CveList, recorded_records
from tests.integration.conftest import Kev
from tests.kev_data import catalogue, entries

from sentinel.api.app import create_app
from sentinel.ingestion.cve_collection import CveCollector, CveListOptions
from sentinel.ingestion.runs import CollectionResult
from sentinel.intelligence.overview import refresh_overview
from sentinel.platform.config import Settings, get_settings
from sentinel.platform.db import Base, SessionFactory, build_engine, build_session_factory
from sentinel.provenance import backup
from sentinel.provenance.backup import BackupError, BackupService
from sentinel.provenance.backup_stores import DirectoryBackupStore
from sentinel.provenance.integrity import check_integrity
from sentinel.provenance.models import Backup
from sentinel.provenance.snapshots import DatabaseSnapshotStore
from sentinel.worker.cli import main

START = datetime(2026, 12, 25, 3, 35, tzinfo=UTC)


class Clock:
    now = START

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def store(tmp_path: Path) -> DirectoryBackupStore:
    return DirectoryBackupStore(tmp_path / "backups")


@pytest.fixture
def service(engine: Engine, store: DirectoryBackupStore, clock: Clock) -> BackupService:
    return BackupService(engine, store, clock)


@pytest.fixture
def empty_url() -> Iterator[str]:
    """Another empty database, dropped afterwards."""
    name = f"sentinel_restore_{os.getpid()}"
    admin = create_engine(ADMIN_URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"CREATE DATABASE {name}"))
    yield make_url(ADMIN_URL).set(database=name).render_as_string(hide_password=False)
    with admin.connect() as connection:
        connection.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
    admin.dispose()


@pytest.mark.case("S6-06.1")
def test_one_backup_a_day_and_the_oldest_go(
    service: BackupService, store: DirectoryBackupStore, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(backup, "KEEP", 2)
    store.put("notes.txt", b"not a backup")
    for _ in range(3):
        for hours in (0, 6, 12, 18):
            clock.now = clock.now.replace(hour=3) + timedelta(hours=hours)
            service.run_if_due()
        clock.now += timedelta(hours=6)
    assert sorted(store.names()) == [
        "notes.txt",
        "sentinel-2026-12-26T033500Z.dump",
        "sentinel-2026-12-27T033500Z.dump",
    ]


def row_hashes(engine: Engine) -> dict[str, tuple[int, str | None]]:
    """The number of rows and a hash of them for each table."""
    with engine.connect() as connection:
        return {
            table.name: tuple(
                connection.execute(
                    text(f"SELECT count(*), md5(string_agg(t::text, '|' ORDER BY t::text)) FROM {table} AS t")  # noqa: S608
                ).one()
            )
            for table in Base.metadata.sorted_tables
        }


@pytest.mark.case("S6-06.2")
def test_a_restored_backup_holds_what_cannot_be_collected_again(
    *,
    kev: Kev,
    engine: Engine,
    session_factory: SessionFactory,
    service: BackupService,
    store: DirectoryBackupStore,
    empty_url: str,
) -> None:
    snapshots = DatabaseSnapshotStore(session_factory)
    kev.service._snapshots = snapshots
    kev.collect(catalogue(entries(3)))
    cve_list = CveList()
    cve_list.publish_archive(*recorded_records())
    CveCollector(engine, cve_list, CveListOptions(), clock=lambda: cve_list.now).collect()
    refresh_overview(session_factory)
    before = row_hashes(engine)
    archive = store.get(service.run())

    subprocess.run(  # noqa: S603
        ["pg_restore", "--no-owner", "--exit-on-error", f"--dbname={empty_url.replace('+psycopg', '')}"],  # noqa: S607
        input=archive,
        check=True,
    )
    restored = build_engine(Settings(database_url=empty_url))
    try:
        after = row_hashes(restored)
        rebuilt = {table.name for table in Base.metadata.sorted_tables if table.info.get("rebuilt")}
        assert before["cve_records"][0] > 0
        assert before["overviews"][0] == 1
        assert {name for name in after if after[name] != before[name]} == {"cve_records", "overviews"}
        assert all(after[name][0] == 0 for name in rebuilt)

        sessions = build_session_factory(restored)
        report = check_integrity(sessions, DatabaseSnapshotStore(sessions))
        assert (report.raw_records, report.problems) == (3, ())
        with pytest.raises(DBAPIError, match="append-only"), sessions.begin() as session:
            session.execute(text("DELETE FROM events"))

        cve_list.now += timedelta(hours=1)
        collector = CveCollector(restored, cve_list, CveListOptions(), clock=lambda: cve_list.now)
        assert collector.collect() is CollectionResult.SUCCEEDED
        assert row_hashes(restored)["cve_records"][0] == before["cve_records"][0]
    finally:
        restored.dispose()


@pytest.mark.case("S6-06.3")
@pytest.mark.parametrize("stored", [b"", b"damaged"])
def test_a_copy_that_differs_does_not_count(
    engine: Engine, session_factory: SessionFactory, tmp_path: Path, stored: bytes
) -> None:
    class Damaging(DirectoryBackupStore):
        def get(self, name: str) -> bytes:
            return stored

    with pytest.raises(BackupError, match="differs"):
        BackupService(engine, Damaging(tmp_path)).run_if_due()
    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(Backup)) == 0


def test_a_failed_dump_says_why_without_the_password(
    engine: Engine, store: DirectoryBackupStore, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    tool = tmp_path / "pg_dump"
    tool.write_text('#!/bin/sh\necho "refused: $*" >&2\nexit 1\n')
    tool.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path), prepend=":")
    with pytest.raises(BackupError, match=r"pg_dump failed: refused: --format=custom") as error:
        BackupService(engine, store).run()
    assert "password=" not in str(error.value)
    assert store.names() == []


@pytest.mark.case("S6-06.4")
def test_a_missing_backup_raises_an_alert(
    engine: Engine, settings: Settings, session_factory: SessionFactory, client: TestClient
) -> None:
    assert client.get("/api/v1/alerts").json() == []
    backed_up = settings.model_copy(update={"backup_store": "directory"})
    with TestClient(create_app(backed_up)) as api:
        (alert,) = api.get("/api/v1/alerts").json()
        assert (alert["subject"], alert["condition"]) == ("backup", "never_succeeded")
        now = datetime.now(UTC)
        for age, count in ((timedelta(hours=49), 1), (timedelta(hours=47), 0)):
            with session_factory.begin() as session:
                session.add(Backup(name=str(age), taken_at=now - age, size_bytes=1, sha256=""))
            alerts = api.get("/api/v1/alerts").json()
            assert [item["condition"] for item in alerts] == ["stale"] * count


@pytest.mark.case("S6-06.7")
@pytest.mark.usefixtures("engine")
@pytest.mark.parametrize(
    ("environment", "exit_code"),
    [
        ({"SENTINEL_BACKUP_STORE": "none"}, 1),
        ({"SENTINEL_BACKUP_STORE": "directory"}, 0),
        # As on the hosted site.
        ({"SENTINEL_BACKUP_STORE": "directory", "SENTINEL_KEEP_CONNECTIONS": "false"}, 0),
    ],
)
def test_backup_command(
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
    tmp_path: Path,
    environment: dict[str, str],
    exit_code: int,
) -> None:
    monkeypatch.setenv("SENTINEL_DATABASE_URL", settings.database_url.get_secret_value())
    for name, value in environment.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("SENTINEL_BACKUP_DIR", str(tmp_path / "backups"))
    get_settings.cache_clear()
    try:
        assert main(["backup"]) == exit_code
    finally:
        get_settings.cache_clear()
    assert len(list(tmp_path.glob("backups/*.dump"))) == 1 - exit_code
