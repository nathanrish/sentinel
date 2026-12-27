from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from tests.attack_data import AttackFiles
from tests.certificate_data import EXCERPT, certificate_list, entry, sha1
from tests.integration.conftest import Kev

from sentinel.ingestion.attack_collection import AttackCollector
from sentinel.ingestion.runs import CollectionResult
from sentinel.ingestion.service import certificates_source
from sentinel.intelligence.models import AttackObjectRow, CertificateRow
from sentinel.platform.db import SessionFactory
from sentinel.provenance.models import RawRecord, Snapshot, SourceRun

URL = "https://source.test/certificates.csv"
type Collect = Callable[[bytes], CollectionResult]


@pytest.fixture
def collect(kev: Kev) -> Collect:
    def run(content: bytes) -> CollectionResult:
        kev.fetcher.payload = content
        kev.now += timedelta(hours=1)
        return kev.service.collect(certificates_source(URL))

    return run


def listed(client: TestClient, **query: Any) -> list[str]:
    response = client.get("/api/v1/certificates", params=query)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == len(body["items"])
    return [item["reason"] for item in body["items"]]


@pytest.mark.case("G6-01.5")
def test_a_new_edition_ends_what_it_no_longer_lists(
    client: TestClient, session_factory: SessionFactory, collect: Collect
) -> None:
    first = certificate_list(entry(1, "Vidar C&C"), entry(2, "Gozi C&C"), entry(3, "Malware C&C"))
    assert collect(first) is CollectionResult.SUCCEEDED
    second = certificate_list(
        entry(1, "Vidar C&C"), entry(3, "Vidar C&C"), entry(4, "Sinkhole"), updated="2026-12-03 10:00:00"
    )
    assert collect(second) is CollectionResult.SUCCEEDED
    with session_factory() as session:
        rows = session.scalars(select(CertificateRow).order_by(CertificateRow.sha1, CertificateRow.id)).all()
        run = session.scalars(select(SourceRun).order_by(SourceRun.started_at.desc()).limit(1)).one()
        assert session.scalars(select(RawRecord)).all() == []
    assert [(row.sha1, row.reason, row.withdrawn_at is None) for row in rows] == [
        (sha1(1), "Vidar C&C", True),
        (sha1(2), "Gozi C&C", False),
        (sha1(3), "Malware C&C", False),
        (sha1(3), "Vidar C&C", True),
        (sha1(4), "Sinkhole", True),
    ]
    assert (run.records_added, run.records_changed, run.records_removed) == (1, 1, 1)
    assert run.snapshot_sha256 is None
    assert "Gozi C&C" not in listed(client)


@pytest.mark.case("G6-01.5")
def test_only_an_unreadable_file_is_stored_whole(
    session_factory: SessionFactory, collect: Collect, kev: Kev
) -> None:
    assert collect(b"<html>") is CollectionResult.FAILED
    with session_factory() as session:
        run = session.scalars(select(SourceRun)).one()
        assert session.scalars(select(Snapshot)).all() == []
    assert run.snapshot_sha256 is not None
    assert kev.snapshots.get(run.snapshot_sha256) == b"<html>"


@pytest.mark.case("G6-01.5")
def test_a_list_that_loses_most_entries_changes_nothing(client: TestClient, collect: Collect) -> None:
    collect(certificate_list(entry(1, "A C&C"), entry(2, "B C&C"), entry(3, "C C&C")))
    assert collect(certificate_list(entry(1, "A C&C"))) is CollectionResult.FAILED
    assert len(listed(client)) == 3


@pytest.mark.case("G6-01.6")
@pytest.mark.parametrize(
    "search",
    [
        "50651a66977ae38a8f2c99440d2d80d11f691eb4",
        "50651A66",
        "50:65:1A:66:97:7A:E3:8A:8F:2C:99:44:0D:2D:80:D1:1F:69:1E:B4",
        " 50 65 1a 66 97 7a ",
        "purerat",
        "Pure RAT",
    ],
)
def test_a_certificate_is_found(client: TestClient, collect: Collect, search: str) -> None:
    collect(EXCERPT.read_bytes())
    (item,) = client.get("/api/v1/certificates", params={"search": search}).json()["items"]
    assert item.pop("observed_at")
    assert item == {
        "sha1": "50651a66977ae38a8f2c99440d2d80d11f691eb4",
        "listed_at": "2026-12-02T10:33:06Z",
        "reason": "PureRAT C&C",
        "family": "PureRAT",
        "software": [],
        "source_name": "SSL Blacklist, abuse.ch",
        "source_url": "https://sslbl.abuse.ch/",
        "classification": "source_claim",
    }


@pytest.mark.case("G6-01.6")
def test_a_search_takes_its_characters_as_they_are(client: TestClient, collect: Collect) -> None:
    collect(EXCERPT.read_bytes())
    assert listed(client, search="%") == []
    assert listed(client, search="_") == []
    assert listed(client, search="sinkhole") == ["Sinkhole"]
    assert listed(client, search="ffffffff") == []
    assert len(listed(client, search="  ")) == 11


@pytest.mark.case("G6-01.6")
def test_the_newest_come_first_in_pages(client: TestClient, collect: Collect) -> None:
    collect(
        certificate_list(
            entry(1, "A C&C", "2025-01-01 00:00:00"),
            entry(2, "B C&C", "2026-01-01 00:00:00"),
            entry(3, "C C&C", "2024-01-01 00:00:00"),
        )
    )
    assert listed(client) == ["B C&C", "A C&C", "C C&C"]
    page = client.get("/api/v1/certificates", params={"limit": 1, "offset": 1}).json()
    assert ([item["reason"] for item in page["items"]], page["total"]) == (["A C&C"], 3)


@pytest.mark.case("G6-01.7")
def test_software_with_the_same_name_is_named(
    client: TestClient, engine: Engine, session_factory: SessionFactory, collect: Collect
) -> None:
    files = AttackFiles()
    files.publish()
    AttackCollector(engine, files).collect()
    with session_factory() as session:
        software = session.scalars(
            select(AttackObjectRow).where(
                AttackObjectRow.kind == "software",
                AttackObjectRow.revoked.is_(False),
                AttackObjectRow.deprecated.is_(False),
            )
        ).first()
    assert software is not None
    spelling = f"{software.name.upper()} C&C"
    collect(certificate_list(entry(1, spelling), entry(2, "Unrelated C&C")))

    (mine,) = client.get("/api/v1/certificates", params={"software": software.attack_id}).json()["items"]
    link = {"kind": "software", "attack_id": software.attack_id, "name": software.name}
    assert (mine["reason"], mine["software"]) == (spelling, [link])
    (other,) = client.get("/api/v1/certificates", params={"search": "unrelated"}).json()["items"]
    assert other["software"] == []
    assert client.get("/api/v1/certificates", params={"software": "S9999"}).status_code == 404
