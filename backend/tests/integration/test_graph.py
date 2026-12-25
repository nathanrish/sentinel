from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from tests.attack_data import AttackFiles
from tests.integration.conftest import Kev
from tests.kev_data import catalogue, entries
from tests.mapping_data import REPORT, edition, mapping

from sentinel.ingestion.attack_collection import AttackCollector
from sentinel.ingestion.service import mappings_source
from sentinel.intelligence.entity_resolution import refresh_affected
from sentinel.platform.db import SessionFactory

FIRST, SECOND, THIRD = "CVE-2026-1001", "CVE-2026-1002", "CVE-2026-1003"


@pytest.fixture(autouse=True)
def graph(engine: Engine, kev: Kev, session_factory: SessionFactory) -> None:
    items = entries(3)
    products = (("Acme", "Router"), ("ACME", "Acme Router"), ("Acme", "Multiple Products"))
    for item, cve_id, (vendor, product) in zip(items, (FIRST, SECOND, THIRD), products, strict=True):
        item |= {"cveID": cve_id, "vendorProject": vendor, "product": product, "vulnerabilityName": cve_id}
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
    refresh_affected(session_factory)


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
