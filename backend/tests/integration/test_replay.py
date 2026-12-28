import gzip
import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from tests.integration.conftest import Kev
from tests.kev_data import catalogue, entries, recorded_catalogue

from sentinel.api.routes import replay
from sentinel.forecasting.models import Forecast
from sentinel.forecasting.replay import reproduce
from sentinel.forecasting.service import ForecastService
from sentinel.platform.config import Settings
from sentinel.platform.db import SessionFactory

REPLAY = "/api/v1/replay"
ALL_ENTRIES = 5000


class _LaterDatetime(datetime):
    """The test's own weeks lie in the future of the real clock."""

    @classmethod
    def now(cls, tz: Any = None) -> datetime:
        return datetime(2027, 6, 1, tzinfo=tz)


@pytest.fixture(autouse=True)
def later(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(replay, "datetime", _LaterDatetime)


@pytest.fixture
def forecasts(session_factory: SessionFactory, kev: Kev) -> ForecastService:
    return ForecastService(session_factory, timedelta(hours=24), clock=lambda: kev.now)


@pytest.fixture
def issued(session_factory: SessionFactory, kev: Kev, forecasts: ForecastService) -> Forecast:
    kev.collect(recorded_catalogue())
    forecasts.update()
    with session_factory() as session:
        return session.scalars(select(Forecast)).one()


def at(client: TestClient, moment: datetime) -> dict[str, Any]:
    response = client.get(REPLAY, params={"at": moment.isoformat()})
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    return found


@pytest.mark.case("O4-01.1")
def test_a_replay_shows_nothing_from_later(
    client: TestClient, kev: Kev, forecasts: ForecastService, issued: Forecast
) -> None:
    first = kev.now
    before = at(client, first)
    # The week passes, the catalogue changes, the forecast is scored and then corrected.
    kev.now = datetime(2027, 1, 4, 5, tzinfo=UTC)
    changed = entries(ALL_ENTRIES)[5:]
    kev.collect(catalogue([*changed, entries(1)[0] | {"dateAdded": "2026-12-29"}], released="2027-01-04"))
    forecasts.update()
    kev.now += timedelta(hours=1)
    forecasts.correct(issued.id, "One entry was wrong.")

    assert at(client, first) == before
    assert before["forecasts"][0]["id"] == str(issued.id)
    assert (before["forecasts"][0]["outcome"], before["forecasts"][0]["corrections"]) == (None, [])
    assert [source["id"] for source in before["sources"]] == ["cisa-kev"]
    assert before["kev_entries"] == len(json.loads(recorded_catalogue())["vulnerabilities"])
    assert (before["kev_weeks"][-1]["week_start"], len(before["kev_weeks"])) == ("2026-12-14", 26)

    scored = at(client, kev.now - timedelta(minutes=30))
    assert scored["kev_entries"] == before["kev_entries"] - 4
    old = next(item for item in scored["forecasts"] if item["id"] == str(issued.id))
    assert (old["outcome"]["count"], old["corrections"]) == (1, [])
    assert scored["sources"][0]["snapshot_sha256"] != before["sources"][0]["snapshot_sha256"]
    last = at(client, kev.now)
    old = next(item for item in last["forecasts"] if item["id"] == str(issued.id))
    assert old["corrections"][0]["explanation"] == "One entry was wrong."


@pytest.mark.case("O4-01.1")
def test_nothing_was_known_before_the_first_collection(client: TestClient, issued: Forecast) -> None:
    empty = at(client, issued.issued_at - timedelta(days=30))
    assert (empty["sources"], empty["kev_entries"], empty["kev_weeks"]) == ([], 0, [])
    assert (empty["forecasts"], empty["withheld"]) == ([], [])
    for wrong in ("2028-01-01T00:00:00Z", "2026-12-24T00:00:00"):
        assert client.get(REPLAY, params={"at": wrong}).status_code == 422


@pytest.mark.case("O4-01.3")
@pytest.mark.case("O4-01.4")
def test_the_evidence_gives_the_forecast_again(client: TestClient, kev: Kev, issued: Forecast) -> None:
    # A later catalogue changes nothing about it.
    kev.collect(catalogue(entries(3), released="2026-12-24"))
    url = f"/api/v1/forecasts/{issued.id}/evidence"
    evidence = client.get(url).json()
    assert (evidence["same_data"], evidence["same_forecast"]) == (True, True)
    assert (evidence["source_name"], evidence["licence"]) == (
        "CISA Known Exploited Vulnerabilities",
        "CC0-1.0",
    )
    file = client.get(f"{url}/file")
    assert file.content == recorded_catalogue()
    assert hashlib.sha256(file.content).hexdigest() == evidence["snapshot_sha256"]
    assert evidence["snapshot_sha256"] in file.headers["content-disposition"]
    assert client.get(f"/api/v1/forecasts/{uuid4()}/evidence").status_code == 404


@pytest.mark.case("O4-01.3")
def test_other_data_or_another_model_do_not_pass(issued: Forecast) -> None:
    dates = [issued.week_start - timedelta(days=20)] * 40
    other = reproduce(issued, dates)
    assert (other.same_data, other.same_forecast) == (False, False)
    issued.model_version = "older/1"
    assert reproduce(issued, dates).same_forecast is None


@pytest.mark.case("O4-01.5")
def test_a_changed_or_lost_file_is_reported(client: TestClient, settings: Settings, issued: Forecast) -> None:
    [file] = settings.snapshot_dir.rglob("*.gz")
    file.write_bytes(gzip.compress(b"{}"))
    url = f"/api/v1/forecasts/{issued.id}/evidence"
    changed = client.get(url)
    assert (changed.status_code, "not the one" in changed.text) == (409, True)
    file.unlink()
    assert client.get(url).status_code == client.get(f"{url}/file").status_code == 404
