from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select, text
from sqlalchemy.exc import IntegrityError
from tests.attack_data import AttackFiles
from tests.integration.conftest import Kev
from tests.kev_data import catalogue, entries
from tests.mapping_data import REPORT, edition, mapping

from sentinel.ingestion.attack_collection import AttackCollector
from sentinel.ingestion.runs import CollectionResult
from sentinel.ingestion.service import mappings_source
from sentinel.intelligence.models import TechniqueClaimRow
from sentinel.platform.db import SessionFactory
from sentinel.provenance.models import SourceRun

type Collect = Callable[..., CollectionResult]


@pytest.fixture
def cve_id(kev: Kev) -> str:
    """A CVE that KEV lists."""
    listed = entries(1)
    kev.collect(catalogue(listed))
    return str(listed[0]["cveID"])


@pytest.fixture
def collect(kev: Kev) -> Collect:
    def run(*mappings: dict[str, Any], **options: str) -> CollectionResult:
        kev.fetcher.payload = edition(*mappings, **options)
        kev.now = kev.now.replace(minute=kev.now.minute + 1)
        return kev.service.collect(mappings_source("https://source.test/mappings.json"))

    return run


@pytest.fixture
def attack(engine: Engine) -> None:
    files = AttackFiles()
    files.publish()
    AttackCollector(engine, files).collect()


def of_cve(client: TestClient, cve_id: str) -> Any:
    response = client.get(f"/api/v1/vulnerabilities/{cve_id}/techniques")
    assert response.status_code == 200, response.text
    return response.json()


def of_technique(client: TestClient, technique_id: str, **params: Any) -> Any:
    path = f"/api/v1/attack/objects/technique/{technique_id}/vulnerabilities"
    response = client.get(path, params=params)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.case("G2-03.2")
@pytest.mark.usefixtures("attack")
def test_a_claim_shows_its_source_and_reports_from_both_sides(
    client: TestClient, cve_id: str, collect: Collect
) -> None:
    assert collect(mapping(cve_id, "T1190")) is CollectionResult.SUCCEEDED
    (claim,) = of_cve(client, cve_id)
    assert claim["technique"] == {
        "kind": "technique",
        "attack_id": "T1190",
        "name": "Exploit Public-Facing Application",
    }
    assert claim["cve_name"]
    assert (claim["type"], claim["comment"]) == ("exploitation_technique", "Sent to a public server.")
    assert claim["report_urls"] == [REPORT]
    assert claim["source_name"] == "Mappings Explorer, Center for Threat-Informed Defense"
    assert (claim["classification"], claim["attack_version"]) == ("source_claim", "16.1")
    assert of_technique(client, "T1190") == {"items": [claim], "total": 1, "limit": 25, "offset": 0}
    assert of_technique(client, "T1059")["total"] == 0


@pytest.mark.case("G2-03.2")
def test_a_claim_is_shown_before_attack_is_loaded(client: TestClient, cve_id: str, collect: Collect) -> None:
    collect(mapping(cve_id, "T1190"))
    (claim,) = of_cve(client, cve_id)
    assert (claim["technique_id"], claim["technique"]) == ("T1190", None)


@pytest.mark.case("G2-03.2")
def test_a_cve_without_claims_has_none_and_an_unknown_one_is_not_found(
    client: TestClient, cve_id: str
) -> None:
    assert of_cve(client, cve_id) == []
    assert client.get("/api/v1/vulnerabilities/CVE-1999-0001/techniques").status_code == 404
    path = "/api/v1/attack/objects/technique/T9999/vulnerabilities"
    assert client.get(path).status_code == 404


@pytest.mark.case("G2-03.3")
@pytest.mark.usefixtures("attack")
def test_a_revoked_technique_leads_to_the_one_that_replaced_it(
    client: TestClient, cve_id: str, collect: Collect
) -> None:
    collect(mapping(cve_id, "T1086"), mapping(cve_id, "T1059.001", mapping_type="primary_impact"))
    stated, current = of_cve(client, cve_id)
    assert (stated["technique_id"], stated["technique"]["name"]) == ("T1086", "PowerShell")
    assert stated["replaced_by"]["attack_id"] == "T1059.001"
    assert current["replaced_by"] is None
    page = of_technique(client, "T1059.001", limit=1)
    assert (page["items"], page["total"]) == ([stated], 2)
    assert of_technique(client, "T1059.001", limit=1, offset=1)["items"] == [current]


def states(sessions: SessionFactory) -> list[tuple[str, str, bool]]:
    with sessions() as session:
        rows = session.scalars(select(TechniqueClaimRow).order_by(TechniqueClaimRow.id))
        return [(row.technique_id, row.comment, row.withdrawn_at is None) for row in rows]


@pytest.mark.case("G2-03.4")
def test_a_withdrawn_or_changed_claim_ends_and_stays_in_the_history(
    client: TestClient, session_factory: SessionFactory, cve_id: str, collect: Collect
) -> None:
    first = [mapping(cve_id, technique, comments="") for technique in ("T1001", "T1002", "T1003", "T1005")]
    collect(*first)
    # The same statements for a later ATT&CK are not a change.
    collect(*first, attack="17.0")
    assert states(session_factory) == [(item["attack_object_id"], "", True) for item in first]

    unreadable = mapping(cve_id, "T1005", references=[])
    collect(first[0], mapping(cve_id, "T1002", comments="Corrected."), unreadable, updated="09/01/2026")
    assert states(session_factory) == [
        ("T1001", "", True),
        ("T1002", "", False),
        ("T1003", "", False),
        ("T1005", "", True),
        ("T1002", "Corrected.", True),
    ]
    assert [claim["technique_id"] for claim in of_cve(client, cve_id)] == ["T1001", "T1002", "T1005"]
    with session_factory() as session:
        run = session.scalars(select(SourceRun).order_by(SourceRun.started_at.desc()).limit(1)).one()
    assert (run.records_added, run.records_changed, run.records_removed, run.records_rejected) == (0, 1, 1, 1)


@pytest.mark.case("G2-03.4")
def test_a_file_that_lost_most_mappings_changes_nothing(
    session_factory: SessionFactory, cve_id: str, collect: Collect
) -> None:
    collect(*(mapping(cve_id, technique) for technique in ("T1001", "T1002", "T1003")))
    before = states(session_factory)
    assert collect(mapping(cve_id, "T1001")) is CollectionResult.FAILED
    assert states(session_factory) == before


@pytest.mark.case("G2-03.5")
@pytest.mark.parametrize("change", ["report_urls = '{}'", "type = 'related'", "classification = 'fact'"])
def test_the_database_refuses_a_claim_without_evidence_or_type(
    session_factory: SessionFactory, cve_id: str, collect: Collect, change: str
) -> None:
    collect(mapping(cve_id, "T1190"))
    with pytest.raises(IntegrityError), session_factory.begin() as session:
        session.execute(text(f"UPDATE technique_claims SET {change}"))  # noqa: S608
