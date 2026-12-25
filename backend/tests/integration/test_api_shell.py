import json
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from sentinel.api.app import create_app
from sentinel.platform.config import Settings
from sentinel.platform.logging import configure_logging


@pytest.fixture
def offline_client(tmp_path: Path) -> TestClient:
    settings = Settings(
        database_url="postgresql+psycopg://user:hunter2@127.0.0.1:1/none", snapshot_dir=tmp_path
    )
    return TestClient(create_app(settings), raise_server_exceptions=False)


@pytest.mark.case("S0-04.1")
def test_health_does_not_need_the_database(offline_client: TestClient) -> None:
    response = offline_client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.case("S0-04.2")
def test_ready_with_a_migrated_database(client: TestClient) -> None:
    assert client.get("/api/v1/ready").status_code == 200


@pytest.mark.case("S0-04.3")
def test_not_ready_reveals_no_connection_details(offline_client: TestClient) -> None:
    response = offline_client.get("/api/v1/ready")
    assert response.status_code == 503
    assert "127.0.0.1" not in response.text
    assert "hunter2" not in response.text


@pytest.mark.case("S0-04.4")
def test_unknown_resource_is_a_problem_document(client: TestClient) -> None:
    response = client.get("/api/v1/nothing")
    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["request_id"] == response.headers["X-Request-ID"]


@pytest.mark.case("S0-04.5")
@pytest.mark.parametrize("path", ["/api/v1/health", "/api/v1/nothing"])
def test_security_headers_are_present(client: TestClient, path: str) -> None:
    headers = client.get(path).headers
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert "default-src 'none'" in headers["Content-Security-Policy"]


@pytest.mark.case("S0-04.6")
def test_a_stranger_can_change_nothing(client: TestClient) -> None:
    paths = client.get("/api/v1/openapi.json").json()["paths"]
    changes = [(method, path) for path, methods in paths.items() for method in methods if method != "get"]
    assert changes
    for method, path in changes:
        url = path.replace("{account_id}", str(uuid.uuid4()))
        response = client.request(method, url, json={}, headers={"Sec-Fetch-Site": "same-origin"})
        assert response.status_code == 401, (method, path)


@pytest.mark.case("S0-04.4")
def test_unexpected_error_reveals_nothing(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(_: object) -> None:
        raise RuntimeError("secret detail")

    monkeypatch.setattr("sentinel.api.routes.sources.list_source_states", fail)
    response = client.get("/api/v1/sources")
    assert response.status_code == 500
    assert response.json()["request_id"] == response.headers["X-Request-ID"]
    assert "secret detail" not in response.text


@pytest.mark.case("S0-04.6")
def test_api_connection_cannot_write(client: TestClient) -> None:
    with client.app.state.session_factory() as session, pytest.raises(DBAPIError, match="read-only"):
        session.execute(text("DELETE FROM sources"))


@pytest.mark.case("S6-03.2")
def test_role_of_the_api_may_only_read(client: TestClient) -> None:
    with client.app.state.session_factory() as session:
        # Even without the read-only transaction.
        session.connection().exec_driver_sql("SET TRANSACTION READ WRITE")
        assert session.scalar(text("SELECT count(*) FROM sources")) == 0
        with pytest.raises(DBAPIError, match="permission denied"):
            session.execute(text("DELETE FROM sources"))


@pytest.mark.case("S6-04.1", "S6-04.2")
def test_request_is_measured(client: TestClient, capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO")
    response = client.get("/api/v1/health")
    line = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert line["status"] == 200
    assert line["duration_ms"] >= 0
    assert line["request_id"] == response.headers["X-Request-ID"]
