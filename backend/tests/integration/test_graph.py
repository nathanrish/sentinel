from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, delete, select, update
from tests.attack_data import AttackFiles
from tests.cve_data import NOW, CveList
from tests.integration.conftest import Kev
from tests.integration.test_cve_collection import record
from tests.kev_data import catalogue, entries
from tests.mapping_data import REPORT, edition, mapping

from sentinel.ingestion.attack_collection import AttackCollector
from sentinel.ingestion.cve_collection import CveCollector, CveListOptions
from sentinel.ingestion.service import mappings_source
from sentinel.intelligence.entity_resolution import refresh_affected
from sentinel.intelligence.models import AffectedEntityRow, AttackReleaseRow, CveRecordRow
from sentinel.platform.db import SessionFactory

FIRST, SECOND, THIRD = "CVE-2026-1001", "CVE-2026-1002", "CVE-2026-1003"


def listed() -> list[dict[str, Any]]:
    items = entries(3)
    products = (("Acme", "Router"), ("ACME", "Acme Router"), ("Acme", "Multiple Products"))
    for item, cve_id, (vendor, product) in zip(items, (FIRST, SECOND, THIRD), products, strict=True):
        item |= {"cveID": cve_id, "vendorProject": vendor, "product": product, "vulnerabilityName": cve_id}
    return items


@pytest.fixture(autouse=True)
def graph(engine: Engine, kev: Kev, session_factory: SessionFactory) -> None:
    items = listed()
    kev.collect(catalogue(items))
    kev.fetcher.payload = edition(
        mapping(FIRST, "T1190"),
        # MITRE has replaced this one by T1059.001.
        mapping(FIRST, "T1086", mapping_type="primary_impact"),
        mapping(SECOND, "T1190"),
    )
    kev.service.collect(mappings_source("https://source.test/mappings.json"))
    files = AttackFiles()
    files.publish()
    AttackCollector(engine, files).collect()
    refresh_affected(session_factory, clock=lambda: kev.now)


def neighbours(client: TestClient, node: str, **params: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    response = client.get(f"/api/v1/graph/{node}", params=params)
    assert response.status_code == 200, response.text
    body = response.json()
    return body["node"], {section["type"]: section for section in body["sections"]}


def ends(section: dict[str, Any]) -> list[tuple[str, str, str]]:
    return [(link["relation"], link["direction"], link["node"]["name"]) for link in section["links"]]


@pytest.mark.case("G4-01.2")
def test_a_vulnerability_leads_to_what_it_affects_and_how_it_is_used(client: TestClient) -> None:
    node, sections = neighbours(client, f"vulnerability/{FIRST}")
    assert node == {"type": "vulnerability", "key": FIRST, "name": FIRST}
    assert ends(sections["product"]) == [("affects", "outgoing", "Router")]
    assert ends(sections["vendor"]) == [("affects", "outgoing", "Acme")]
    assert ends(sections["technique"]) == [
        ("exploitation_technique", "outgoing", "Exploit Public-Facing Application"),
        ("primary_impact", "outgoing", "PowerShell"),
    ]
    assert [link["node"]["key"] for link in sections["technique"]["links"]] == ["T1190", "T1059.001"]


@pytest.mark.case("G4-01.2")
def test_every_link_can_be_followed_back(client: TestClient) -> None:
    start, sections = neighbours(client, f"vulnerability/{FIRST}")
    for section in sections.values():
        for link in section["links"]:
            _, back = neighbours(client, f"{link['node']['type']}/{link['node']['key']}")
            assert (link["relation"], "incoming", start["name"]) in ends(back["vulnerability"])
    router = sections["product"]["links"][0]["node"]["key"]
    _, sections = neighbours(client, f"product/{router}")
    assert ends(sections["vendor"]) == [("made_by", "outgoing", "Acme")]
    _, sections = neighbours(client, f"vendor/{sections['vendor']['links'][0]['node']['key']}")
    assert ends(sections["product"]) == [("made_by", "incoming", "Router")]
    assert sections["vulnerability"]["total"] == 3


@pytest.mark.case("G4-01.2")
def test_attack_objects_lead_to_each_other(client: TestClient) -> None:
    _, sections = neighbours(client, "technique/T1190")
    users = {kind: section for kind, section in sections.items() if kind != "vulnerability"}
    assert users
    for kind, section in users.items():
        for link in section["links"]:
            assert link["statements"][0]["evidence"], link
            _, back = neighbours(client, f"{kind}/{link['node']['key']}")
            assert (link["relation"], "outgoing", "Exploit Public-Facing Application") in ends(
                back["technique"]
            )


@pytest.mark.case("G4-01.1")
def test_a_long_list_is_cut_and_says_so(client: TestClient) -> None:
    _, sections = neighbours(client, "technique/T1190", limit=1)
    found = sections["vulnerability"]
    assert (len(found["links"]), found["total"], found["cut"]) == (1, 2, True)
    _, sections = neighbours(client, "technique/T1190", limit=2)
    found = sections["vulnerability"]
    assert (len(found["links"]), found["total"], found["cut"]) == (2, 2, False)
    assert client.get("/api/v1/graph/technique/T1190?limit=101").status_code == 422


@pytest.mark.case("G4-01.3")
def test_each_link_names_its_source_and_evidence(client: TestClient) -> None:
    _, sections = neighbours(client, f"vulnerability/{SECOND}")
    (link,) = sections["product"]["links"]
    assert link["statements"][0].pop("known_since")
    assert link["statements"] == [
        {
            "source_name": "CISA Known Exploited Vulnerabilities",
            "classification": "source_claim",
            # What the source wrote, not the name that is shown.
            "text": "ACME Acme Router",
            "evidence": [
                {
                    "name": "CISA Known Exploited Vulnerabilities",
                    "url": f"https://www.cisa.gov/known-exploited-vulnerabilities-catalog?field_cve={SECOND}",
                }
            ],
        }
    ]
    (link,) = sections["technique"]["links"]
    (statement,) = link["statements"]
    assert statement["evidence"] == [{"name": "reports.test", "url": REPORT}]


@pytest.mark.case("G4-01.1")
@pytest.mark.parametrize(
    "node", ["vulnerability/CVE-1999-0001", "vendor/abc", "vendor/9" + "9" * 25, "product/0", "group/G9999"]
)
def test_an_unknown_node_is_not_found(client: TestClient, node: str) -> None:
    assert client.get(f"/api/v1/graph/{node}").status_code == 404


def totals(client: TestClient, node: str, on: str | None = None) -> dict[str, int]:
    _, sections = neighbours(client, node, **({"on": on} if on else {}))
    return {kind: section["total"] for kind, section in sections.items()}


@pytest.fixture
def later(kev: Kev) -> Callable[[int], None]:
    """Moves the clock to a day of January 2027. The first collection was on 23 December 2026."""

    def move(day: int) -> None:
        kev.now = datetime(2027, 1, day, 12, tzinfo=UTC)

    return move


@pytest.mark.case("G3-01.1")
@pytest.mark.case("G3-01.2")
def test_a_withdrawn_link_ends_and_past_days_keep_it(
    client: TestClient, kev: Kev, session_factory: SessionFactory, later: Callable[[int], None]
) -> None:
    with session_factory.begin() as session:
        session.execute(update(AttackReleaseRow).values(retrieved_at=datetime(2027, 1, 5, tzinfo=UTC)))
    before = totals(client, f"vulnerability/{FIRST}")
    assert before == {"product": 1, "vendor": 1, "technique": 2}

    later(10)
    changed = listed()
    changed[0] |= {"product": "Switch"}
    changed[1] |= {"product": "Switch"}
    kev.collect(catalogue(changed))
    kev.fetcher.payload = edition(mapping(FIRST, "T1190"), mapping(SECOND, "T1190"), updated="01/10/2027")
    kev.service.collect(mappings_source("https://source.test/mappings.json"))
    refresh_affected(session_factory, clock=lambda: kev.now)

    assert totals(client, f"vulnerability/{FIRST}") == {"product": 1, "vendor": 1, "technique": 1}
    assert totals(client, f"vulnerability/{FIRST}", "2027-01-10") == totals(client, f"vulnerability/{FIRST}")
    assert totals(client, f"vulnerability/{FIRST}", "2027-01-09") == before
    # Before the first collection nothing was known.
    assert totals(client, f"vulnerability/{FIRST}", "2026-12-22") == {}

    _, sections = neighbours(client, f"vulnerability/{FIRST}", on="2027-01-09")
    (link,) = sections["product"]["links"]
    assert link["node"]["name"] == "Router"
    assert link["statements"][0]["known_since"].startswith("2026-12-23")
    _, sections = neighbours(client, f"vulnerability/{FIRST}")
    assert sections["product"]["links"][0]["statements"][0]["known_since"].startswith("2027-01-10")
    vendor = sections["vendor"]["links"][0]["node"]["key"]
    _, sections = neighbours(client, f"vendor/{vendor}", on="2027-01-09")
    assert ends(sections["product"]) == [("made_by", "incoming", "Router")]


@pytest.mark.case("G3-01.1")
def test_attack_links_are_those_of_the_release_that_was_loaded(
    client: TestClient, session_factory: SessionFactory
) -> None:
    with session_factory.begin() as session:
        session.execute(update(AttackReleaseRow).values(retrieved_at=datetime(2027, 1, 5, 9, tzinfo=UTC)))
    response = client.get("/api/v1/graph/technique/T1190?on=2027-01-05")
    assert response.json()["known_at"].startswith("2027-01-05T23:59:59")
    assert "group" in totals(client, "technique/T1190", "2027-01-05")
    assert client.get("/api/v1/graph/technique/T1190?on=2027-01-04").status_code == 404
    # The link is known, but the technique has no name yet.
    _, sections = neighbours(client, f"vulnerability/{SECOND}", on="2027-01-04")
    assert ends(sections["technique"]) == [("exploitation_technique", "outgoing", "T1190")]


@pytest.mark.case("G3-01.3")
def test_a_missing_record_withdraws_nothing(
    client: TestClient, engine: Engine, session_factory: SessionFactory
) -> None:
    item = record(1001)
    item["containers"]["cna"]["affected"] = [
        {"vendor": "Acme", "product": "Library", "defaultStatus": "affected"}
    ]
    files = CveList()
    files.publish_archive(item)
    CveCollector(engine, files, CveListOptions(), clock=lambda: NOW).collect()
    refresh_affected(session_factory)
    assert totals(client, f"vulnerability/{FIRST}")["product"] == 2

    # As after a backup was restored, which does not hold the CVE List.
    with session_factory.begin() as session:
        session.execute(delete(CveRecordRow))
    refresh_affected(session_factory)
    assert totals(client, f"vulnerability/{FIRST}")["product"] == 2
    with session_factory() as session:
        assert not session.scalars(
            select(AffectedEntityRow).where(AffectedEntityRow.withdrawn_at.is_not(None))
        ).all()
