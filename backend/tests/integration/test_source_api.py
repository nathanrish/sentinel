import pytest
from fastapi.testclient import TestClient
from tests.integration.conftest import Kev
from tests.kev_data import catalogue, entries

from sentinel.ingestion.domain import FetchError


@pytest.fixture
def _good_then_failed(kev: Kev) -> None:
    kev.collect(catalogue(entries(3)))
    kev.collect(FetchError("The source answered HTTP 403."))


@pytest.mark.case("S1-06.2")
@pytest.mark.usefixtures("_good_then_failed")
def test_failure_does_not_hide_the_last_success(client: TestClient) -> None:
    source = client.get("/api/v1/sources").json()[0]
    assert source["last_success_at"] == "2026-12-23T19:00:00Z"
    assert source["source_version"] == "2026.12.23"
    assert source["last_failure"]["error_summary"] == "The source answered HTTP 403."


@pytest.mark.case("S1-06.2")
def test_failure_clears_after_a_success(client: TestClient, kev: Kev) -> None:
    kev.collect(FetchError("The source answered HTTP 403."))
    assert client.get("/api/v1/sources").json()[0]["freshness"] == "never_collected"
    kev.collect(catalogue(entries(3)))
    assert client.get("/api/v1/sources").json()[0]["last_failure"] is None


@pytest.mark.case("S1-06.3")
@pytest.mark.usefixtures("_good_then_failed")
def test_runs_are_newest_first(client: TestClient) -> None:
    failed, succeeded = client.get("/api/v1/sources/cisa-kev/runs").json()
    assert (failed["status"], failed["error_code"], failed["records_added"]) == (
        "failed",
        "fetch_failed",
        None,
    )
    assert (succeeded["status"], succeeded["records_added"]) == ("succeeded", 3)
    assert client.get("/api/v1/sources/unknown/runs").status_code == 404
