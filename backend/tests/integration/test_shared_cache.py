"""What a CDN may keep (ADR-047)."""

import pytest
from fastapi import Depends, Request
from fastapi.testclient import TestClient
from tests.integration.conftest import Kev, SignIn
from tests.kev_data import catalogue, entries

from sentinel.accounts.domain import Role
from sentinel.api.access import current_member
from sentinel.api.caching import shared_cache

MINUTES = "public, max-age=0, s-maxage=300, stale-while-revalidate=300"


def policy(client: TestClient, path: str, status: int = 200) -> str:
    response = client.get(f"/api/v1{path}")
    assert response.status_code == status, path
    return response.headers["Cache-Control"]


@pytest.mark.case("S7-07.1")
@pytest.mark.parametrize(
    "path",
    ["/overview", "/sources", "/vulnerabilities", "/vendors", "/quantum/standards", "/scenarios/example"],
)
def test_public_answers_may_be_kept_for_minutes(client: TestClient, path: str) -> None:
    assert policy(client, path) == MINUTES


@pytest.mark.case("S7-07.1")
def test_attack_releases_may_be_kept_for_longer(client: TestClient) -> None:
    longer = "public, max-age=0, s-maxage=3600, stale-while-revalidate=86400"
    assert policy(client, "/attack/releases") == longer


@pytest.mark.case("S7-07.2")
def test_nothing_personal_is_kept(secure_client: TestClient, sign_in: SignIn) -> None:
    paths = secure_client.get("/api/v1/openapi.json").json()["paths"]
    # Every route that a stranger may not read says so with 401.
    guarded = [
        path.removeprefix("/api/v1")
        for path, methods in paths.items()
        if "401" in methods.get("get", {}).get("responses", {}) and "{" not in path
    ]
    assert {"/accounts", "/reading-list", "/lab/experiments"} <= set(guarded)
    for path in guarded:
        assert policy(secure_client, path, status=401) == "no-store"
    assert policy(secure_client, "/session") == "no-store"
    sign_in(Role.ADMINISTRATOR)
    for path in [*guarded, "/session"]:
        assert policy(secure_client, path) == "no-store"


@pytest.mark.case("S7-07.2")
def test_looking_at_who_asks_wins_over_a_wrong_mark(client: TestClient) -> None:
    @client.app.get("/api/v1/wrong", dependencies=[Depends(shared_cache())])
    def _wrong(request: Request) -> bool:
        return current_member(request) is None

    assert policy(client, "/wrong") == "no-store"


@pytest.mark.case("S7-07.3")
def test_errors_and_the_state_of_the_server_are_not_kept(client: TestClient) -> None:
    for path in ("/health", "/ready", "/alerts"):
        assert policy(client, path) == "no-store"
    assert policy(client, "/vulnerabilities/CVE-2026-0001", status=404) == "no-store"
    assert policy(client, "/vulnerabilities?limit=0", status=422) == "no-store"


@pytest.mark.case("S7-07.4")
def test_the_graph_with_its_verdicts_is_not_kept(client: TestClient, kev: Kev) -> None:
    listed = entries(1)
    kev.collect(catalogue(listed))
    assert policy(client, f"/graph/vulnerability/{listed[0]['cveID']}") == "no-store"
