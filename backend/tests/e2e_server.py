"""Serves the API over a throwaway database that holds recorded data. For browser tests.

With the argument "outage", the data is three days old and every later collection failed.
"""

import atexit
import os
import sys
from collections.abc import Iterator
from datetime import date, timedelta

import uvicorn
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, select, text, update
from sqlalchemy.engine import make_url

from sentinel.api.app import create_app
from sentinel.forecasting.service import ForecastService
from sentinel.ingestion.attack_collection import AttackCollector
from sentinel.ingestion.cve_collection import CveCollector, CveListOptions
from sentinel.ingestion.domain import FetchError
from sentinel.ingestion.epss_collection import EpssCollector, EpssOptions
from sentinel.ingestion.nvd_collection import NvdCollector
from sentinel.ingestion.service import (
    CollectionService,
    actors_source,
    certificates_source,
    kev_source,
    mappings_source,
)
from sentinel.intelligence.entity_resolution import refresh_affected
from sentinel.platform.config import Settings
from sentinel.platform.db import build_engine, build_session_factory
from sentinel.provenance.models import SourceRun
from sentinel.provenance.snapshots import FileSnapshotStore
from tests.actor_data import EXCERPT as ACTORS
from tests.attack_data import AttackFiles
from tests.certificate_data import EXCERPT as CERTIFICATES
from tests.conftest import ADMIN_URL, BACKEND
from tests.cve_data import NOW, CveList, recorded_records
from tests.epss_data import EpssFiles
from tests.kev_data import recorded_catalogue
from tests.mapping_data import EXCERPT as MAPPINGS
from tests.nvd_data import NvdApi, record

OUTAGE = "outage" in sys.argv
DATABASE = "sentinel_e2e_outage" if OUTAGE else "sentinel_e2e"
PORT = 8001 if OUTAGE else 8000


class RecordedFetcher:
    def fetch(self, url: str) -> bytes:
        files = {"mappings": MAPPINGS, "actors": ACTORS, "certificates": CERTIFICATES}
        return files[url].read_bytes() if url in files else recorded_catalogue()


class NothingAnswers:
    def fetch(self, _: str) -> bytes:
        raise FetchError("The source answered HTTP 503.", 503)

    def stream(self, _: str) -> Iterator[bytes]:
        raise FetchError("The source answered HTTP 503.", 503)


def fail_every_source(engine: Engine, settings: Settings) -> None:
    sessions = build_session_factory(engine)
    age = timedelta(days=3)
    with sessions.begin() as session:
        session.execute(
            update(SourceRun).values(
                started_at=SourceRun.started_at - age, finished_at=SourceRun.finished_at - age
            )
        )
    down = NothingAnswers()
    service = CollectionService(engine, down, FileSnapshotStore(settings.snapshot_dir))
    service.collect(kev_source("recorded"))
    service.collect(mappings_source("mappings"))
    service.collect(actors_source("actors"))
    service.collect(certificates_source("certificates"))
    AttackCollector(engine, down).collect()
    CveCollector(engine, down, CveListOptions()).collect()
    EpssCollector(engine, down, EpssOptions(backfill_days=0)).collect()
    NvdCollector(engine, down).collect()
    with sessions() as session:
        failed = session.scalars(select(SourceRun.source_id).where(SourceRun.status == "failed")).all()
    if len(failed) != 8:
        raise RuntimeError(f"Only these sources failed: {failed}")


def main() -> None:
    admin = create_engine(ADMIN_URL, isolation_level="AUTOCOMMIT")

    def drop() -> None:
        with admin.connect() as connection:
            connection.execute(text(f"DROP DATABASE IF EXISTS {DATABASE} WITH (FORCE)"))

    drop()
    with admin.connect() as connection:
        connection.execute(text(f"CREATE DATABASE {DATABASE}"))
    atexit.register(drop)

    url = make_url(ADMIN_URL).set(database=DATABASE).render_as_string(hide_password=False)
    os.environ["SENTINEL_DATABASE_URL"] = url
    command.upgrade(Config(BACKEND / "alembic.ini"), "head")
    settings = Settings(api_uses_reader_role=True)
    engine = build_engine(settings)
    snapshots = FileSnapshotStore(settings.snapshot_dir)
    service = CollectionService(engine, RecordedFetcher(), snapshots)
    service.collect(kev_source("recorded"))
    service.collect(mappings_source("mappings"))
    service.collect(actors_source("actors"))
    service.collect(certificates_source("certificates"))
    ForecastService(build_session_factory(engine), settings.kev_stale_after).update()
    cve_list = CveList()
    cve_list.publish_archive(*recorded_records())
    CveCollector(engine, cve_list, CveListOptions(), clock=lambda: NOW).collect()
    refresh_affected(build_session_factory(engine))
    files = EpssFiles()
    files.publish(date(2026, 6, 10), {"CVE-2026-35458": 0.002}, model="v2025.03.14")
    files.publish(date(2026, 6, 15), {"CVE-2026-35458": 0.004})
    files.publish(date(2026, 12, 24), {"CVE-2026-35458": 0.00606})
    EpssCollector(engine, files, EpssOptions(backfill_days=200)).collect()
    attack = AttackFiles()
    attack.publish()
    AttackCollector(engine, attack).collect()
    nvd_api = NvdApi()
    nvd_api.publish(record("CVE-2026-35458", NOW))
    NvdCollector(engine, nvd_api, clock=lambda: NOW).collect()
    if OUTAGE:
        fail_every_source(engine, settings)
    engine.dispose()
    uvicorn.run(create_app(settings), host="127.0.0.1", port=PORT, log_config=None)


if __name__ == "__main__":
    main()
