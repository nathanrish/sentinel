from datetime import date
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient

from sentinel.api.app import create_app
from sentinel.platform.config import Settings
from sentinel.quantum.domain import Exposure, classify
from sentinel.quantum.standards import DEADLINES, STANDARDS, Status

# Where the authorities publish. Another one needs a deliberate addition here.
AUTHORITIES = {
    "csrc.nist.gov",
    "www.federalregister.gov",
    "media.defense.gov",
    "digital-strategy.ec.europa.eu",
}


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(Settings()))


@pytest.mark.case("Q2-01.1")
def test_the_three_standards_link_to_nist_with_status_and_date(client: TestClient) -> None:
    catalogue = client.get("/api/v1/quantum/standards").json()
    found = {item["id"]: item for item in catalogue["standards"]}
    for number, algorithm in (("203", "ML-KEM"), ("204", "ML-DSA"), ("205", "SLH-DSA")):
        standard = found[f"FIPS {number}"]
        assert standard["algorithm"] == algorithm
        assert (standard["status"], standard["published_on"]) == ("final", "2024-08-13")
        assert standard["url"] == f"https://csrc.nist.gov/pubs/fips/{number}/final"
    assert date.fromisoformat(catalogue["checked_on"]) >= date(2026, 12, 27)


@pytest.mark.case("Q2-01.1")
def test_every_entry_links_to_an_authority_and_only_finished_ones_have_a_date() -> None:
    for entry in (*STANDARDS, *DEADLINES):
        address = urlsplit(entry.url)
        assert (address.scheme, address.hostname in AUTHORITIES) == ("https", True), entry.id
    for standard in STANDARDS:
        assert (standard.status is Status.FINAL) == (standard.published_on is not None)
        # The catalogue and the classification agree on what is finished.
        expected = Exposure.RESISTANT if standard.status is Status.FINAL else Exposure.UNSTANDARDISED
        assert classify(standard.algorithm).exposure is expected
    assert [item.by for item in DEADLINES] == sorted(item.by for item in DEADLINES)
    assert all(item.binds for item in DEADLINES)


@pytest.mark.case("Q3-01.3")
def test_the_api_classifies_names_and_never_says_safe(client: TestClient) -> None:
    response = client.get("/api/v1/quantum/exposure", params={"name": ["RSA-2048", "AES-Foo"]})
    assert response.json() == [
        {
            "name": "RSA-2048",
            "exposure": "vulnerable",
            "purposes": ["key_establishment", "signature"],
            "not_understood": [],
        },
        {"name": "AES-Foo", "exposure": "unknown", "purposes": [], "not_understood": ["FOO"]},
    ]
    assert client.get("/api/v1/quantum/exposure").status_code == 422
