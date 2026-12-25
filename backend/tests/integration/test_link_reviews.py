from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select
from sqlalchemy.exc import DBAPIError
from tests.attack_data import AttackFiles
from tests.integration.conftest import SAME_ORIGIN, Kev, SignIn
from tests.kev_data import catalogue, entries
from tests.mapping_data import edition, mapping

from sentinel.accounts.domain import Role
from sentinel.accounts.models import AuditEntry
from sentinel.ingestion.attack_collection import AttackCollector
from sentinel.ingestion.service import mappings_source
from sentinel.intelligence.entity_resolution import refresh_affected
from sentinel.intelligence.link_reviews import LinkReviewRow
from sentinel.intelligence.models import TechniqueClaimRow
from sentinel.platform.db import SessionFactory

CVE = "CVE-2026-1001"
TECHNIQUE_LINK = {
    "start": {"type": "vulnerability", "key": CVE},
    "relation": "exploitation_technique",
    "end": {"type": "technique", "key": "T1190"},
}


@pytest.fixture(autouse=True)
def graph(engine: Engine, kev: Kev, session_factory: SessionFactory) -> None:
    [item] = entries(1)
    item |= {"cveID": CVE, "vendorProject": "Acme", "product": "Router"}
    kev.collect(catalogue([item]))
    kev.fetcher.payload = edition(mapping(CVE, "T1190"))
    kev.service.collect(mappings_source("https://source.test/mappings.json"))
    files = AttackFiles()
    files.publish()
    AttackCollector(engine, files).collect()
    refresh_affected(session_factory, clock=lambda: kev.now)


def send(
    client: TestClient, verdict: str = "disputed", reason: str = "No report says so.", **link: Any
) -> Any:
    body = TECHNIQUE_LINK | {"verdict": verdict, "reason": reason} | link
    return client.post("/api/v1/graph/reviews", json=body, headers=SAME_ORIGIN)


def reviews(
    client: TestClient, node: str = f"vulnerability/{CVE}", **params: Any
) -> dict[str, list[tuple[str, str]]]:
    sections = client.get(f"/api/v1/graph/{node}", params=params).json()["sections"]
    return {
        link["node"]["type"]: [(item["author"], item["verdict"]) for item in link["reviews"]]
        for section in sections
        for link in section["links"]
        if link["reviews"]
    }


@pytest.mark.case("G5-01.1")
def test_a_dispute_is_kept_beside_the_source(
    secure_client: TestClient, sign_in: SignIn, session_factory: SessionFactory
) -> None:
    def source() -> list[tuple[Any, ...]]:
        with session_factory() as session:
            return [tuple(row) for row in session.execute(select(TechniqueClaimRow.__table__))]

    before = source()
    analyst = sign_in(Role.ANALYST)
    response = send(secure_client)
    assert response.status_code == 201, response.text
    saved = response.json()
    assert (saved["author"], saved["verdict"], saved["reason"]) == ("Asha", "disputed", "No report says so.")
    assert datetime.now(UTC) - datetime.fromisoformat(saved["at"]) < timedelta(minutes=1)
    assert reviews(secure_client) == {"technique": [("Asha", "disputed")]}
    assert source() == before
    with session_factory() as session:
        entry = session.scalars(select(AuditEntry)).one()
    assert (entry.account_id, entry.target) == (analyst, f"{CVE} exploitation_technique T1190: disputed")


@pytest.mark.case("G5-01.1")
def test_a_vendor_link_is_reviewed_from_both_ends(secure_client: TestClient, sign_in: SignIn) -> None:
    sign_in(Role.ANALYST)
    sections = secure_client.get(f"/api/v1/graph/vulnerability/{CVE}").json()["sections"]
    vendor = next(section for section in sections if section["type"] == "vendor")["links"][0]["node"]
    end = {"type": "vendor", "key": vendor["key"]}
    assert send(secure_client, "supported", relation="affects", end=end).status_code == 201
    assert reviews(secure_client) == {"vendor": [("Asha", "supported")]}
    assert reviews(secure_client, f"vendor/{vendor['key']}") == {"vulnerability": [("Asha", "supported")]}


@pytest.mark.case("G5-01.3")
def test_each_analyst_has_one_standing_verdict(
    secure_client: TestClient, sign_in: SignIn, session_factory: SessionFactory
) -> None:
    sign_in(Role.ANALYST, "Bo")
    send(secure_client, "supported")
    sign_in(Role.ANALYST)
    send(secure_client, "disputed")
    assert reviews(secure_client) == {"technique": [("Asha", "disputed"), ("Bo", "supported")]}
    send(secure_client, "supported", "The report says so on page 3.")
    assert reviews(secure_client) == {"technique": [("Asha", "supported"), ("Bo", "supported")]}
    send(secure_client, "withdrawn")
    assert reviews(secure_client) == {"technique": [("Bo", "supported")]}

    yesterday = date.today() - timedelta(days=1)  # noqa: DTZ011 - any earlier day will do
    assert reviews(secure_client, on=str(yesterday)) == {}
    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(LinkReviewRow)) == 4
    with pytest.raises(DBAPIError, match="append-only"), session_factory.begin() as session:
        session.execute(LinkReviewRow.__table__.delete())


@pytest.mark.case("G5-01.4")
@pytest.mark.parametrize(
    ("change", "status"),
    [
        ({"end": {"type": "technique", "key": "T1059"}}, 404),
        ({"end": {"type": "vendor", "key": "999999"}}, 404),
        ({"relation": "primary_impact"}, 404),
        # The other way round.
        ({"start": TECHNIQUE_LINK["end"], "end": TECHNIQUE_LINK["start"]}, 404),
        ({"reason": "  "}, 422),
        ({"verdict": "maybe"}, 422),
    ],
)
def test_nonsense_is_refused(
    secure_client: TestClient, sign_in: SignIn, session_factory: SessionFactory, change: Any, status: int
) -> None:
    sign_in(Role.ANALYST)
    assert send(secure_client, **change).status_code == status
    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(LinkReviewRow)) == 0


@pytest.mark.case("G1-01.2")
def test_a_viewer_cannot_review(secure_client: TestClient, sign_in: SignIn) -> None:
    sign_in(Role.VIEWER)
    assert send(secure_client).status_code == 403
