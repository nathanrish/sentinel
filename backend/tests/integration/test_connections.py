import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, make_url, text

from sentinel.api.app import create_app
from sentinel.platform.config import Settings


@pytest.mark.case("S0-08.7")
@pytest.mark.parametrize(("keep_connections", "held"), [(False, 0), (True, 1)])
def test_connections_held_between_requests(
    engine: Engine, database_url: str, tmp_path: Path, keep_connections: bool, held: int
) -> None:
    name = f"held_{keep_connections}"
    url = make_url(database_url).update_query_dict({"application_name": name})
    settings = Settings(
        database_url=url.render_as_string(hide_password=False),
        keep_connections=keep_connections,
        snapshot_dir=tmp_path,
    )
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/v1/sources").status_code == 200
        assert _settles_at(engine, name, held)


def _settles_at(engine: Engine, name: str, held: int) -> bool:
    """PostgreSQL drops a closed connection from its list a moment after the client closes it."""
    query = text("SELECT count(*) FROM pg_stat_activity WHERE application_name = :name")
    for _ in range(20):
        with engine.connect() as connection:
            if connection.scalar(query, {"name": name}) == held:
                return True
        time.sleep(0.1)
    return False
