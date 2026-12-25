from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select, text
from sqlalchemy.exc import IntegrityError
from tests.cve_data import NOW, CveList
from tests.integration.conftest import Kev
from tests.integration.test_cve_collection import record
from tests.kev_data import catalogue, entries

from sentinel.ingestion.cve_collection import CveCollector, CveListOptions
from sentinel.intelligence.entity_resolution import refresh_affected
from sentinel.intelligence.models import EntityMergeRow
from sentinel.intelligence.naming import SameVendor, Separate
from sentinel.platform.db import SessionFactory

type Load = Callable[[list[tuple[str, str]], list[list[dict[str, Any]]]], None]
RENAMED = SameVendor(("Acme", "Old Name"), "It changed its name.", "https://reports.test/name")


@pytest.fixture
def load(engine: Engine, kev: Kev, session_factory: SessionFactory) -> Load:
    """Lists CVE-2026-1001 and on in KEV, with a vendor and product each, and what their records name."""

    def run(listed: list[tuple[str, str]], affected: list[list[dict[str, Any]]]) -> None:
        items = entries(len(listed))
        for number, (item, (vendor, product)) in enumerate(zip(items, listed, strict=True), 1001):
            item |= {
                "cveID": f"CVE-2026-{number}",
                "vendorProject": vendor,
                "product": product,
                "dateAdded": f"2026-11-{number - 1000:02}",
            }
        kev.collect(catalogue(items))
        records = []
        for number, products in enumerate(affected, 1001):
            item = record(number)
            item["containers"]["cna"]["affected"] = products
            records.append(item)
        if records:
            files = CveList()
            files.publish_archive(*records)
            CveCollector(engine, files, CveListOptions(), clock=lambda: NOW).collect()
        refresh_affected(session_factory, [], [])

    return run


def product(vendor: str, name: str, status: str = "affected") -> dict[str, Any]:
    return {"vendor": vendor, "product": name, "defaultStatus": status}


def get(client: TestClient, path: str) -> Any:
    response = client.get(f"/api/v1{path}")
    assert response.status_code == 200, response.text
    return response.json()


def vendors(client: TestClient, search: str = "") -> dict[str, dict[str, Any]]:
    return {item["name"]: item for item in get(client, f"/vendors?search={search}")["items"]}


@pytest.mark.case("G2-01.6")
def test_a_vendor_and_a_cve_show_merged_names_and_what_was_written(client: TestClient, load: Load) -> None:
    load(
        [("Acme", "Router"), ("Acme", "Multiple Products"), ("Other", "Router")],
        [[product("ACME Inc.", "Acme  router")], [product("acme", "switch")], [product("acme", "library")]],
    )
    page = get(client, "/vendors")
    assert page["total"] == 2
    acme, other = page["items"]
    assert (acme["name"], acme["cve_count"], acme["kev_count"]) == ("Acme", 3, 2)
    assert (other["name"], other["cve_count"], other["kev_count"]) == ("Other", 1, 1)
    # Any spelling finds it.
    assert get(client, "/vendors?search=acme inc")["items"] == [acme]
    assert get(client, "/vendors?search=%25")["total"] == 0

    detail = get(client, f"/vendors/{acme['id']}")
    assert [(item["name"], item["method"]) for item in detail["other_names"]] == [
        ("ACME Inc.", "spelling"),
        ("acme", "spelling"),
    ]
    assert [(item["name"], item["cve_count"], item["kev_count"]) for item in detail["products"]] == [
        ("Router", 1, 1),
        ("library", 1, 0),
        ("switch", 1, 0),
    ]
    cves = get(client, f"/vendors/{acme['id']}/vulnerabilities?limit=2")
    assert ([item["cve_id"] for item in cves["items"]], cves["total"]) == (
        ["CVE-2026-1003", "CVE-2026-1002"],
        3,
    )
    router = detail["products"][0]["id"]
    cves = get(client, f"/vendors/{acme['id']}/vulnerabilities?product_id={router}")
    assert [item["cve_id"] for item in cves["items"]] == ["CVE-2026-1001"]

    stated, repeated = get(client, "/vulnerabilities/CVE-2026-1001/affected")
    assert (stated["source_id"], stated["vendor_spelling"], stated["product_spelling"]) == (
        "cisa-kev",
        "Acme",
        "Router",
    )
    assert (repeated["source_name"], repeated["vendor_spelling"], repeated["product_spelling"]) == (
        "CVE List",
        "ACME Inc.",
        "Acme router",
    )
    assert stated["vendor"] == repeated["vendor"] == {"id": acme["id"], "name": "Acme"}
    assert stated["product"] == repeated["product"] == {"id": router, "name": "Router"}
    assert get(client, "/vulnerabilities/CVE-2026-1002/affected")[0]["product"] is None


@pytest.mark.case("G2-01.6")
def test_unknown_vendors_and_cves_are_not_found(client: TestClient, load: Load) -> None:
    load([("Acme", "Router")], [])
    (row,) = get(client, "/vulnerabilities/CVE-2026-1001/affected")
    for path in (
        "/vendors/999999",
        # A product, not a vendor.
        f"/vendors/{row['product']['id']}",
        "/vendors/999999/vulnerabilities",
        "/vulnerabilities/CVE-1999-0001/affected",
    ):
        assert client.get(f"/api/v1{path}").status_code == 404


@pytest.mark.case("G2-01.3")
def test_a_reversed_merge_restores_both_entities_and_their_links(
    client: TestClient, session_factory: SessionFactory, load: Load
) -> None:
    load([("Acme", "Router"), ("Old Name", "Old Name Router")], [])

    def shown() -> dict[str, Any]:
        items = vendors(client)
        return {
            name: (
                item,
                get(client, f"/vendors/{item['id']}"),
                get(client, f"/vendors/{item['id']}/vulnerabilities"),
            )
            for name, item in items.items()
        }

    before = shown()
    assert set(before) == {"Acme", "Old Name"}

    refresh_affected(session_factory, [RENAMED], [])
    (merged,) = shown().values()
    assert merged[0]["cve_count"] == 2
    assert merged[1]["other_names"][0] | {"merged_at": None} == {
        "name": "Old Name",
        "method": "review",
        "reason": RENAMED.reason,
        "source_url": RENAMED.url,
        "merged_at": None,
    }
    # The products of both are now one as well.
    assert [item["cve_count"] for item in merged[1]["products"]] == [2]

    refresh_affected(session_factory, [], [])
    assert shown() == before
    with session_factory() as session:
        ended = session.scalars(select(EntityMergeRow)).all()
    assert len(ended) == 2
    assert all(row.ended_at for row in ended)


@pytest.mark.case("G2-01.3")
def test_a_decision_separates_names_that_the_rule_merged(
    client: TestClient, session_factory: SessionFactory, load: Load
) -> None:
    load([("Acme", "Router"), ("ACME", "Router")], [])
    assert len(vendors(client)) == 1
    refresh_affected(session_factory, [], [Separate("ACME", None, "Another company.")])
    assert {name: item["cve_count"] for name, item in vendors(client).items()} == {"Acme": 1, "ACME": 1}


@pytest.mark.case("G2-01.3")
def test_an_unchanged_merge_is_not_written_again(session_factory: SessionFactory, load: Load) -> None:
    load([("Acme", "Router"), ("ACME", "router")], [])
    refresh_affected(session_factory, [], [])
    with session_factory() as session:
        merges = session.scalars(select(EntityMergeRow)).all()
    assert [row.ended_at for row in merges] == [None, None]


@pytest.mark.case("G2-01.7")
def test_the_address_of_a_merged_vendor_still_leads_to_it(
    client: TestClient, session_factory: SessionFactory, load: Load
) -> None:
    load([("Acme", "Router"), ("Old Name", "Switch")], [])
    old = vendors(client)["Old Name"]["id"]
    refresh_affected(session_factory, [RENAMED], [])
    assert get(client, f"/vendors/{old}")["name"] == "Acme"
    assert get(client, f"/vendors/{old}/vulnerabilities")["total"] == 2


@pytest.mark.case("G2-01.8")
def test_products_that_are_not_affected_or_not_named_are_left_out(client: TestClient, load: Load) -> None:
    patched = product("Acme", "Old model", "unaffected")
    fixed_from = product("Acme", "New model", "unaffected") | {
        "versions": [{"version": "1", "status": "affected", "lessThan": "2", "versionType": "custom"}]
    }
    load(
        [("Acme", "Router")],
        [[patched, fixed_from, product("n/a", "n/a"), product("Acme", "Unclear", "unknown")]],
    )
    named = [
        item["product_spelling"]
        for item in get(client, "/vulnerabilities/CVE-2026-1001/affected")
        if item["source_id"] == "cve-list"
    ]
    assert named == ["New model", "Unclear"]


@pytest.mark.case("G2-01.8")
def test_an_entry_that_cisa_removed_no_longer_counts(
    client: TestClient, kev: Kev, session_factory: SessionFactory
) -> None:
    listed = entries(24)
    listed[-1] |= {"vendorProject": "Gone Vendor"}
    kev.collect(catalogue(listed))
    refresh_affected(session_factory)
    assert "Gone Vendor" in vendors(client, "gone")
    kev.collect(catalogue(listed[:-1]))
    refresh_affected(session_factory)
    assert vendors(client, "gone") == {}


@pytest.mark.case("G2-01.5")
def test_the_database_refuses_a_reviewed_merge_without_a_source(
    session_factory: SessionFactory, load: Load
) -> None:
    load([("Acme", "Router"), ("ACME", "Switch")], [])
    with pytest.raises(IntegrityError, match="evidence"), session_factory.begin() as session:
        session.execute(text("UPDATE entity_merges SET method = 'review'"))
