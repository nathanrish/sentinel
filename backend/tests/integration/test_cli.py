import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from uuid import uuid4

import pytest
from sqlalchemy import select
from tests.kev_data import catalogue, entries

from sentinel.intelligence.overview import OverviewRow
from sentinel.platform.config import Settings, get_settings
from sentinel.platform.db import SessionFactory
from sentinel.provenance.models import Snapshot, SourceRun
from sentinel.worker.cli import main


@pytest.fixture
def feed_url() -> Iterator[str]:
    class Feed(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            found = self.path == "/kev.json"
            self.send_response(200 if found else 404)
            self.end_headers()
            self.wfile.write(catalogue(entries(2)) if found else b"")

        def log_message(self, *_: object) -> None: ...

    server = HTTPServer(("127.0.0.1", 0), Feed)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


@pytest.mark.case("S1-08.3")
@pytest.mark.usefixtures("engine")
@pytest.mark.parametrize(("path", "exit_code"), [("/kev.json", 0), ("/missing.json", 1)])
def test_exit_code_shows_the_result(
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
    feed_url: str,
    path: str,
    exit_code: int,
) -> None:
    monkeypatch.setenv("SENTINEL_DATABASE_URL", settings.database_url.get_secret_value())
    monkeypatch.setenv("SENTINEL_SNAPSHOT_DIR", str(settings.snapshot_dir))
    monkeypatch.setenv("SENTINEL_KEV_URL", feed_url + path)
    get_settings.cache_clear()
    try:
        assert main(["collect", "kev"]) == exit_code
    finally:
        get_settings.cache_clear()


@pytest.mark.usefixtures("engine")
def test_forecast_commands(
    monkeypatch: pytest.MonkeyPatch, settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("SENTINEL_DATABASE_URL", settings.database_url.get_secret_value())
    get_settings.cache_clear()
    try:
        assert main(["forecast"]) == 0
        assert "KEV has never been collected completely." in capsys.readouterr().out
        assert main(["correct-forecast", str(uuid4()), "A note."]) == 1
        assert "There is no forecast" in capsys.readouterr().err
    finally:
        get_settings.cache_clear()


@pytest.mark.case("S0-08.4", "S7-01.4")
@pytest.mark.parametrize(("path", "exit_code"), [("/kev.json", 0), ("/missing.json", 1)])
def test_update_runs_the_whole_job_once(
    *,
    monkeypatch: pytest.MonkeyPatch,
    session_factory: SessionFactory,
    settings: Settings,
    capsys: pytest.CaptureFixture[str],
    feed_url: str,
    path: str,
    exit_code: int,
) -> None:
    monkeypatch.setenv("SENTINEL_DATABASE_URL", settings.database_url.get_secret_value())
    monkeypatch.setenv("SENTINEL_SNAPSHOT_STORE", "database")
    monkeypatch.setenv("SENTINEL_SNAPSHOT_DIR", str(settings.snapshot_dir))
    monkeypatch.setenv("SENTINEL_KEV_URL", feed_url + path)
    # These come from the real network.
    monkeypatch.setenv("SENTINEL_ATTACK_ENABLED", "false")
    monkeypatch.setenv("SENTINEL_MAPPINGS_ENABLED", "false")
    monkeypatch.setenv("SENTINEL_ACTORS_ENABLED", "false")
    monkeypatch.setenv("SENTINEL_CERTIFICATES_ENABLED", "false")
    monkeypatch.setenv("SENTINEL_CVE_ENABLED", "false")
    monkeypatch.setenv("SENTINEL_EPSS_ENABLED", "false")
    monkeypatch.setenv("SENTINEL_NVD_ENABLED", "false")
    monkeypatch.setenv("SENTINEL_NEW_CVE_FORECASTS_ENABLED", "false")
    get_settings.cache_clear()
    try:
        assert main(["update"]) == exit_code
    finally:
        get_settings.cache_clear()

    with session_factory() as session:
        run = session.scalars(select(SourceRun)).one()
        stored = session.scalars(select(Snapshot.sha256)).all()
        overview = session.get(OverviewRow, 1)
    assert overview is not None
    assert len(overview.content["exploited"]) == (2 if exit_code == 0 else 0)
    assert stored == ([run.snapshot_sha256] if exit_code == 0 else [])
    assert not settings.snapshot_dir.exists()
    # The forecast is updated after a failed collection too.
    assert "forecast" in capsys.readouterr().out


@pytest.mark.case("S7-01.6")
def test_overview_is_rebuilt_without_a_collection(
    monkeypatch: pytest.MonkeyPatch, session_factory: SessionFactory, settings: Settings
) -> None:
    monkeypatch.setenv("SENTINEL_DATABASE_URL", settings.database_url.get_secret_value())
    get_settings.cache_clear()
    try:
        assert main(["overview"]) == 0
    finally:
        get_settings.cache_clear()
    with session_factory() as session:
        assert session.get(OverviewRow, 1) is not None
        assert session.scalars(select(SourceRun)).all() == []
