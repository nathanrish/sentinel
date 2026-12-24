from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from itertools import count
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select
from sqlalchemy.exc import IntegrityError
from tests.attack_data import AttackFiles, Item, bundle, excerpt, find
from tests.integration.conftest import Kev
from tests.kev_data import catalogue, entries

from sentinel.ingestion import attack_collection
from sentinel.ingestion.adapters.attack import INDEX_URL, release_url
from sentinel.ingestion.attack_collection import AttackCollector
from sentinel.ingestion.runs import CollectionResult
from sentinel.intelligence.models import AttackObjectRow, AttackRelationshipRow, AttackReleaseRow
from sentinel.platform.db import SessionFactory
from sentinel.provenance.models import SourceRun

URL = "/api/v1/attack"
NOW = datetime(2026, 12, 24, 14, tzinfo=UTC)

type Collect = Callable[..., CollectionResult]


@pytest.fixture
def files() -> AttackFiles:
    return AttackFiles()


@pytest.fixture
def collect(engine: Engine, files: AttackFiles) -> Collect:
    times = (NOW + timedelta(minutes=minute) for minute in count())

    def run(database_limit_mb: int | None = None) -> CollectionResult:
        files.requested.clear()
        return AttackCollector(engine, files, database_limit_mb, clock=lambda: next(times)).collect()

    return run


@pytest.fixture
def loaded(files: AttackFiles, collect: Collect) -> None:
    files.publish()
    assert collect() is CollectionResult.SUCCEEDED


def last_run(sessions: SessionFactory) -> SourceRun:
    with sessions() as session:
        return session.scalars(select(SourceRun).order_by(SourceRun.started_at.desc())).first() or SourceRun()


def without_mimikatz(items: dict[str, Item]) -> list[Item]:
    tool = find(items, "tool", "Mimikatz")["id"]
    return [
        item
        for item in items.values()
        if tool not in (item["id"], item.get("source_ref"), item.get("target_ref"))
    ]


def get(client: TestClient, path: str, **params: Any) -> Any:
    response = client.get(f"{URL}/{path}", params=params)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.case("S5-01.2")
@pytest.mark.usefixtures("loaded")
def test_older_release_stays_readable(
    client: TestClient, session_factory: SessionFactory, files: AttackFiles, collect: Collect
) -> None:
    items = excerpt()
    sub = next(item for item in items.values() if item.get("x_mitre_is_subtechnique"))
    sub["name"] = "PowerShell, renamed"
    files.publish("21.0", without_mimikatz(items))
    assert collect() is CollectionResult.SUCCEEDED

    run = last_run(session_factory)
    assert run.source_version == "21.0"
    # The tool and the relationship that named it are gone.
    assert (run.records_added, run.records_changed, run.records_removed) == (0, 1, 2)

    assert [item["version"] for item in get(client, "releases")] == ["21.0", "20.2"]
    path = "objects/technique/T1059.001"
    assert get(client, path)["name"] == "PowerShell, renamed"
    old = get(client, path, version="20.2")
    assert (old["name"], old["release"]["version"]) == ("PowerShell", "20.2")

    assert get(client, "objects", kind="software")["total"] == 0
    assert client.get(f"{URL}/objects/software/S0002").status_code == 404
    assert get(client, "objects", kind="software", version="20.2")["items"][0]["name"] == "Mimikatz"
    group = "objects/group/G0007"
    assert "software" not in {item["kind"] for item in get(client, group)["related"]}
    assert {"kind": "software", "count": 1} in get(client, group, version="20.2")["related"]


@pytest.mark.usefixtures("loaded")
def test_object_that_returns_gets_a_new_state(
    client: TestClient, files: AttackFiles, collect: Collect
) -> None:
    items = excerpt()
    for version, content in (("21.0", without_mimikatz(items)), ("22.0", list(items.values()))):
        files.publish(version, content)
        assert collect() is CollectionResult.SUCCEEDED
    totals = [
        get(client, "objects", kind="software", version=version)["total"]
        for version in ("20.2", "21.0", "22.0")
    ]
    assert totals == [1, 0, 1]


@pytest.mark.usefixtures("loaded")
def test_known_release_is_not_downloaded_again(
    session_factory: SessionFactory, files: AttackFiles, collect: Collect
) -> None:
    assert collect() is CollectionResult.SUCCEEDED
    assert files.requested == [INDEX_URL]
    run = last_run(session_factory)
    assert (run.source_version, run.records_seen, run.records_added) == ("20.2", 34, 0)


def test_failed_load_leaves_nothing_behind(
    monkeypatch: pytest.MonkeyPatch,
    client: TestClient,
    session_factory: SessionFactory,
    files: AttackFiles,
    collect: Collect,
) -> None:
    files.publish()
    apply = attack_collection._apply

    def fail_on_relationships(session: Any, table: Any, *arguments: Any) -> Any:
        if table is AttackRelationshipRow:
            raise RuntimeError("lost connection")
        return apply(session, table, *arguments)

    with monkeypatch.context() as patch:
        patch.setattr(attack_collection, "_apply", fail_on_relationships)
        with pytest.raises(RuntimeError):
            collect()
    with session_factory() as session:
        for table in (AttackReleaseRow, AttackObjectRow, AttackRelationshipRow):
            assert session.scalar(select(func.count()).select_from(table)) == 0
    empty = get(client, "objects")
    assert (empty["release"], empty["total"]) == (None, 0)
    assert collect() is CollectionResult.SUCCEEDED


def test_file_with_another_release_is_refused(
    session_factory: SessionFactory, files: AttackFiles, collect: Collect
) -> None:
    files.publish()
    files.files[release_url("20.2")] = bundle(excerpt().values(), "20.1")
    assert collect() is CollectionResult.FAILED
    assert last_run(session_factory).error_code == "malformed_payload"


def test_full_database_stops_a_new_release_only(
    session_factory: SessionFactory, files: AttackFiles, collect: Collect
) -> None:
    files.publish()
    assert collect(database_limit_mb=1) is CollectionResult.FAILED
    assert last_run(session_factory).error_code == "storage_limit"
    assert collect() is CollectionResult.SUCCEEDED
    assert collect(database_limit_mb=1) is CollectionResult.SUCCEEDED


@pytest.mark.case("S5-02.1")
@pytest.mark.usefixtures("loaded")
@pytest.mark.parametrize(
    ("change", "constraint"),
    [
        ({"reference_ids": []}, "evidence"),
        ({"reference_ids": None}, "reference_ids"),
        ({"type": None}, "type"),
        ({"type": "resembles"}, "type"),
        ({"classification": None}, "classification"),
        ({"source_id": "nobody"}, "source_id"),
    ],
)
def test_relationship_needs_a_type_and_evidence(
    session_factory: SessionFactory, change: dict[str, Any], constraint: str
) -> None:
    with session_factory() as session:
        known = session.scalars(select(AttackRelationshipRow).limit(1)).one()
        columns = {column.key for column in AttackRelationshipRow.__table__.columns} - {"id"}
        values = {name: getattr(known, name) for name in columns} | {"stix_id": uuid4()}
        session.add(AttackRelationshipRow(**values))
        session.flush()
        session.add(AttackRelationshipRow(**values | {"stix_id": uuid4()} | change))
        with pytest.raises(IntegrityError, match=constraint):
            session.flush()


@pytest.mark.usefixtures("loaded")
def test_relationships_show_who_says_so_and_why(client: TestClient) -> None:
    path = "objects/technique/T1059.001"
    related = {item["kind"]: item["count"] for item in get(client, path)["related"]}
    assert related == {"group": 1, "campaign": 1, "mitigation": 1}
    (claim,) = get(client, f"{path}/relationships", related="group")
    assert claim["other"] == {"kind": "group", "attack_id": "G0007", "name": "APT28"}
    assert (claim["type"], claim["direction"]) == ("uses", "incoming")
    assert (claim["source_name"], claim["classification"]) == ("MITRE ATT&CK for Enterprise", "source_claim")
    assert len(claim["evidence"]) == 3
    assert all(item["url"].startswith("https://") for item in claim["evidence"])

    (own,) = get(client, f"{path}/relationships", related="mitigation")
    assert own["evidence"][0]["name"] == "MITRE ATT&CK"
    (used,) = get(client, "objects/group/G0007/relationships", related="software")
    assert (used["direction"], used["other"]["name"]) == ("outgoing", "Mimikatz")


@pytest.mark.case("S5-02.2")
@pytest.mark.usefixtures("loaded")
def test_no_link_between_a_cve_and_a_technique_is_invented(client: TestClient, kev: Kev) -> None:
    listed = entries(1)
    cve_id = listed[0]["cveID"]
    listed[0]["shortDescription"] = "Exploit Public-Facing Application (T1190) allows access."
    assert kev.collect(catalogue(listed)) is CollectionResult.SUCCEEDED

    cve = client.get(f"/api/v1/vulnerabilities/{cve_id}").json()
    assert not {"techniques", "attack", "related"} & cve.keys()
    technique = get(client, "objects/technique/T1190")
    assert {item["kind"] for item in technique["related"]} == {"group"}
    assert cve_id not in str(technique)


@pytest.mark.usefixtures("loaded")
def test_objects_are_listed_and_filtered(client: TestClient) -> None:
    def ids(**params: Any) -> list[str]:
        return [item["attack_id"] for item in get(client, "objects", **params)["items"]]

    assert ids() == ["T1059", "T1059.001", "T1190"]
    assert ids(include_retired=True) == ["T1059", "T1059.001", "T1086", "T1174", "T1190"]
    assert ids(search="powershell") == ["T1059.001"]
    assert ids(search="t1059") == ["T1059", "T1059.001"]
    assert ids(kind="group", search="fancy bear") == ["G0007"]
    assert ids(tactic="TA0001") == ["T1190"]
    assert ids(limit=1, offset=1) == ["T1059.001"]


@pytest.mark.usefixtures("loaded")
def test_detail_links_to_other_objects(client: TestClient) -> None:
    parent = get(client, "objects/technique/T1059")
    assert [item["attack_id"] for item in parent["techniques"]] == ["T1059.001"]
    assert [item["name"] for item in parent["tactics"]] == ["Execution"]
    assert get(client, "objects/technique/T1059.001")["parent"]["attack_id"] == "T1059"
    tactic = get(client, "objects/tactic/TA0002")
    assert [item["attack_id"] for item in tactic["techniques"]] == ["T1059"]
    revoked = get(client, "objects/technique/T1086")
    assert (revoked["revoked"], revoked["replaced_by"]["attack_id"]) == (True, "T1059.001")
    # A retired mitigation has the same ID as this technique.
    names = {get(client, f"objects/{kind}/T1190")["name"] for kind in ("technique", "mitigation")}
    assert names == {"Exploit Public-Facing Application", "Exploit Public-Facing Application Mitigation"}


@pytest.mark.usefixtures("loaded")
@pytest.mark.parametrize(
    ("path", "status"),
    [
        ("objects/technique/T9999", 404),
        ("objects/technique/T1059?version=19.0", 404),
        ("objects?version=19.0", 404),
        ("objects/technique/nothing", 422),
        ("objects/person/T1059", 422),
    ],
)
def test_unknown_objects_and_releases(client: TestClient, path: str, status: int) -> None:
    assert client.get(f"{URL}/{path}").status_code == status


@pytest.mark.case("S7-03.1")
@pytest.mark.usefixtures("loaded")
def test_matrix_counts_groups_by_technique(client: TestClient) -> None:
    matrix = get(client, "matrix")
    assert matrix["release"]["version"] == "20.2"
    assert len(matrix["tactics"]) == 15
    found = {item["attack_id"]: item for item in matrix["techniques"]}
    # Neither sub-techniques nor what MITRE retired.
    assert set(found) == {"T1059", "T1190"}
    # APT28 uses the sub-technique PowerShell.
    assert (found["T1059"]["groups"], found["T1059"]["tactics"]) == (1, ["TA0002"])
    assert client.get(f"{URL}/matrix?version=19.0").status_code == 404


def test_matrix_without_a_release(client: TestClient) -> None:
    assert get(client, "matrix") == {"release": None, "tactics": [], "techniques": []}
