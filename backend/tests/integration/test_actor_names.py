from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from tests.actor_data import REPORT, actor, actor_list
from tests.attack_data import AttackFiles, excerpt, find
from tests.integration.conftest import Kev

from sentinel.ingestion.attack_collection import AttackCollector
from sentinel.ingestion.runs import CollectionResult
from sentinel.ingestion.service import actors_source
from sentinel.intelligence.models import ActorRecordRow
from sentinel.platform.db import SessionFactory

type Collect = Callable[..., CollectionResult]
ATTACK, MISP = "MITRE ATT&CK for Enterprise", "MISP galaxy, threat actors"


@pytest.fixture(autouse=True)
def attack(engine: Engine) -> None:
    """APT28 as recorded, and a second group that ATT&CK also calls Sednit."""
    items = excerpt()
    apt28 = find(items, "intrusion-set", "APT28")
    second = apt28 | {
        "id": "intrusion-set--00000000-0000-4000-8000-000000000001",
        "name": "Second Group",
        "aliases": ["Second Group", "Sednit"],
        "external_references": [
            reference | {"external_id": "G9001"} if "external_id" in reference else reference
            for reference in apt28["external_references"]
        ],
    }
    files = AttackFiles()
    files.publish(items=[*items.values(), second])
    AttackCollector(engine, files).collect()


@pytest.fixture
def collect(kev: Kev) -> Collect:
    def run(*actors: dict[str, Any], version: int = 365) -> CollectionResult:
        kev.fetcher.payload = actor_list(*actors, version=version)
        return kev.service.collect(actors_source("https://source.test/actors.json"))

    return run


def names(client: TestClient, group: str = "G0007") -> tuple[dict[str, list[tuple[str, str]]], Any]:
    response = client.get(f"/api/v1/attack/objects/group/{group}/names")
    assert response.status_code == 200, response.text
    body = response.json()
    claims = {
        item["name"]: [(claim["source_name"], claim["holder"]) for claim in item["claims"]]
        for item in body["names"]
    }
    return claims, body["records"]


@pytest.mark.case("G2-02.1")
def test_each_name_has_its_source_and_nothing_is_merged(client: TestClient, collect: Collect) -> None:
    collect(actor(1, "FANCY BEAR", "Blue Athena", "fancy-bear"), actor(2, "Unrelated"))
    claims, records = names(client)
    assert next(iter(claims)) == "APT28"
    assert claims["APT28"] == [(ATTACK, "APT28")]
    assert claims["Fancy Bear"] == [(ATTACK, "APT28"), (MISP, "FANCY BEAR")]
    # ATT&CK does not use this one, so it is not a name of the group.
    assert "Blue Athena" not in claims
    (record,) = records
    assert record.pop("observed_at")
    assert record == {
        "source_name": MISP,
        "source_url": "https://www.misp-galaxy.org/threat-actor/",
        "classification": "source_claim",
        "name": "FANCY BEAR",
        "aliases": ["Blue Athena", "fancy-bear"],
        "shared_names": ["FANCY BEAR"],
        "groups": [{"kind": "group", "attack_id": "G0007", "name": "APT28"}],
        "report_urls": [REPORT],
    }


@pytest.mark.case("G2-02.2")
def test_every_side_of_a_disagreement_is_shown(client: TestClient, collect: Collect) -> None:
    collect(actor(1, "Other", "Sednit"), actor(2, "Third", "SOFACY", "G9001"))
    claims, records = names(client)
    assert claims["Sednit"] == [(ATTACK, "APT28"), (ATTACK, "Second Group"), (MISP, "Other")]
    assert claims["Sofacy"] == [(ATTACK, "APT28"), (MISP, "Third")]
    # An entry may name a group by its ATT&CK ID.
    assert [(item["name"], [group["attack_id"] for group in item["groups"]]) for item in records] == [
        ("Other", ["G0007", "G9001"]),
        ("Third", ["G0007", "G9001"]),
    ]


@pytest.mark.case("G2-02.1")
def test_names_are_shown_without_a_second_source(client: TestClient) -> None:
    claims, records = names(client, "G9001")
    assert claims == {
        "Second Group": [(ATTACK, "Second Group")],
        "Sednit": [(ATTACK, "Second Group"), (ATTACK, "APT28")],
    }
    assert records == []
    assert client.get("/api/v1/attack/objects/group/G9999/names").status_code == 404


@pytest.mark.case("G2-02.4")
def test_a_new_edition_ends_what_it_no_longer_says(
    client: TestClient, session_factory: SessionFactory, collect: Collect
) -> None:
    collect(actor(1, "A", "Sednit"), actor(2, "B", "Sofacy"), actor(3, "C"))
    assert collect(actor(1, "A"), actor(3, "C"), version=366) is CollectionResult.SUCCEEDED
    claims, records = names(client)
    assert (claims["Sofacy"], records) == ([(ATTACK, "APT28")], [])
    with session_factory() as session:
        rows = session.scalars(select(ActorRecordRow).order_by(ActorRecordRow.id)).all()
    assert [(row.name, row.aliases, row.withdrawn_at is None) for row in rows] == [
        ("A", ["Sednit"], False),
        ("B", ["Sofacy"], False),
        ("C", [], True),
        ("A", [], True),
    ]
    assert collect(actor(3, "C"), version=367) is CollectionResult.SUCCEEDED
    assert collect(actor(4, "D"), version=368) is CollectionResult.FAILED
