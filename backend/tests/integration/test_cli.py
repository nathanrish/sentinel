import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from uuid import uuid4

import pytest
from tests.kev_data import catalogue, entries

from sentinel.platform.config import Settings, get_settings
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
