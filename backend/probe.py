"""Test of Neon only: prints the size of the database and how long queries and pages take."""

import time

from fastapi.testclient import TestClient
from sqlalchemy import text

from sentinel.api.asgi import app
from sentinel.platform.config import get_settings
from sentinel.platform.db import build_engine

PAGES = [
    "ready",
    "overview",
    "sources",
    "vulnerabilities",
    "vulnerabilities?q=apache",
    "vulnerabilities/CVE-2021-44228",
    "vulnerabilities/CVE-2021-44228/epss",
    "vendors",
    "attack/matrix",
    "certificates",
    "forecasts/kev-weekly",
    "replay?at=2026-12-20T00:00:00Z",
]


def main() -> None:
    engine = build_engine(get_settings())
    with engine.connect() as connection:
        print("PROBE version", connection.scalar(text("show server_version")))
        for name in ("shared_buffers", "max_connections"):
            print("PROBE", name, connection.scalar(text(f"show {name}")))
        print(
            "PROBE size_mb", connection.scalar(text("select pg_database_size(current_database())/1048576.0"))
        )
        rows = connection.execute(
            text(
                "select c.relname, pg_total_relation_size(c.oid)/1048576 mb from pg_class c "
                "join pg_namespace n on n.oid=c.relnamespace where c.relkind='r' and n.nspname not in ('pg_catalog','information_schema') "
                "order by 2 desc limit 5"
            )
        )
        for row in rows:
            print("PROBE table", row.relname, row.mb)
    for _ in range(3):
        start = time.perf_counter()
        with engine.connect() as connection:
            connection.execute(text("select 1"))
        print(f"PROBE connect_ms {(time.perf_counter() - start) * 1000:.0f}")
    client = TestClient(app)
    for page in PAGES:
        times = []
        for _ in range(3):
            start = time.perf_counter()
            status = client.get(f"/api/v1/{page}").status_code
            times.append(f"{(time.perf_counter() - start) * 1000:.0f}")
        print("PROBE page", page, status, "ms", *times)


main()
