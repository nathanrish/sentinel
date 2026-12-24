"""Serves the API over a throwaway database that holds recorded data. For browser tests."""

import atexit
import os
from datetime import date

import uvicorn
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from sentinel.api.app import create_app
from sentinel.forecasting.service import ForecastService
from sentinel.ingestion.attack_collection import AttackCollector
from sentinel.ingestion.cve_collection import CveCollector, CveListOptions
from sentinel.ingestion.epss_collection import EpssCollector, EpssOptions
from sentinel.ingestion.nvd_collection import NvdCollector
from sentinel.ingestion.service import CollectionService, kev_source
from sentinel.platform.config import Settings
from sentinel.platform.db import build_engine, build_session_factory
from sentinel.provenance.snapshots import FileSnapshotStore
from tests.attack_data import AttackFiles
from tests.conftest import ADMIN_URL, BACKEND
from tests.cve_data import NOW, CveList, recorded_records
from tests.epss_data import EpssFiles
from tests.kev_data import recorded_catalogue
from tests.nvd_data import NvdApi, record

DATABASE = "sentinel_e2e"


class RecordedFetcher:
    def fetch(self, _: str) -> bytes:
        return recorded_catalogue()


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
    settings = Settings()
    engine = build_engine(settings)
    snapshots = FileSnapshotStore(settings.snapshot_dir)
    CollectionService(engine, RecordedFetcher(), snapshots).collect(kev_source("recorded"))
    ForecastService(build_session_factory(engine), settings.kev_stale_after).update()
    cve_list = CveList()
    cve_list.publish_archive(*recorded_records())
    CveCollector(engine, cve_list, CveListOptions(), clock=lambda: NOW).collect()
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
    engine.dispose()
    uvicorn.run(create_app(settings), host="127.0.0.1", port=8000, log_config=None)


if __name__ == "__main__":
    main()
