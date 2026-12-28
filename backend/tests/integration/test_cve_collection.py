import time
from collections.abc import Callable
from datetime import timedelta
from statistics import quantiles
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event, select, text
from tests.cve_data import NOW, CveList
from tests.integration.conftest import Kev
from tests.kev_data import catalogue, entries

from sentinel.ingestion import cve_collection
from sentinel.ingestion.adapters.cve_list import CHANGE_LOG_URL, archive_url, record_url
from sentinel.ingestion.cve_collection import CveCollector, CveListOptions
from sentinel.ingestion.domain import FetchError
from sentinel.ingestion.runs import CollectionResult
from sentinel.intelligence.models import CveRecordRow
from sentinel.platform.db import SessionFactory
from sentinel.provenance.models import SourceRun

URL = "/api/v1/vulnerabilities"


# 300,000 records, with a filter value on every fourth to hundredth of them.
LARGE_LIST = """
INSERT INTO cve_records (cve_id, rejected, issuer, name, products, published_at, updated_at, cvss_score,
    cvss_severity, cvss_version, cvss_provider, scores, weaknesses, cwe_ids, description,
    content_sha256, retrieved_at)
SELECT 'CVE-2020-' || 100000 + n, false, 'acme',
    'Flaw ' || n || (ARRAY[' overflow', ' injection', ' leak', ' bypass'])[n % 4 + 1],
    'vendor' || n % 100 || ' product' || n % 5000, timestamptz '2015-01-01' + n * interval '20 minutes',
    now(), 5,
    (ARRAY['critical', 'high', 'medium', 'low'])[n / 4 % 4 + 1], '3.1', 'acme', '[]', '[]',
    ARRAY['CWE-' || 70 + n % 10], md5(n::text) || ' lets a remote attacker run code',
    sha256(n::text::bytea), now()
FROM generate_series(1, 300000) AS n
"""


def cvss(score: float, version: str = "3.1") -> dict[str, Any]:
    key = f"cvssV{version.replace('.', '_')}"
    return {key: {"version": version, "baseScore": score, "vectorString": f"CVSS:{version}/AV:N"}}


def record(number: int, published: str = "2026-12-01", **changes: Any) -> dict[str, Any]:
    """A small record. The changes apply to the issuer's part, except for "adp" and "updated"."""
    adp, updated = changes.pop("adp", []), changes.pop("updated", published)
    issuer = {
        "providerMetadata": {"shortName": "acme"},
        "title": f"Flaw {number}",
        "descriptions": [{"lang": "en", "value": f"Long text about flaw {number}."}],
        "affected": [{"vendor": "Acme", "product": f"Gateway{number}", "versions": []}],
    }
    return {
        "cveMetadata": {
            "cveId": f"CVE-2026-{number}",
            "state": "PUBLISHED",
            "datePublished": f"{published}T00:00:00",
            "dateUpdated": f"{updated}T00:00:00Z",
        },
        "containers": {"cna": issuer | changes, "adp": adp},
    }


@pytest.fixture
def cve_list() -> CveList:
    return CveList()


@pytest.fixture
def collect(engine: Engine, cve_list: CveList) -> Callable[..., CollectionResult]:
    def run(**options: Any) -> CollectionResult:
        cve_list.requested.clear()
        collector = CveCollector(engine, cve_list, CveListOptions(**options), clock=lambda: cve_list.now)
        return collector.collect()

    return run


type Collect = Callable[..., CollectionResult]


def stored(sessions: SessionFactory) -> dict[str, CveRecordRow]:
    with sessions() as session:
        return {row.cve_id: row for row in session.scalars(select(CveRecordRow))}


def last_run(sessions: SessionFactory) -> SourceRun:
    with sessions() as session:
        return session.scalars(select(SourceRun).order_by(SourceRun.started_at.desc()).limit(1)).one()


@pytest.mark.case("S3-01.2")
def test_interrupted_load_continues_without_duplicates(
    session_factory: SessionFactory, cve_list: CveList, collect: Collect, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cve_collection, "_BATCH_SIZE", 2)
    real_save, batches = cve_collection._save, []

    def fail_on_the_second(session: Any, rows: Any) -> Any:
        batches.append(rows)
        if len(batches) == 2:
            raise FetchError("The connection was lost.")
        return real_save(session, rows)

    cve_list.publish_archive(*(record(number) for number in range(1001, 1006)))
    monkeypatch.setattr(cve_collection, "_save", fail_on_the_second)
    assert collect() is CollectionResult.FAILED
    assert len(stored(session_factory)) == 2

    cve_list.now += timedelta(hours=1)
    assert collect() is CollectionResult.SUCCEEDED
    assert len(stored(session_factory)) == 5
    run = last_run(session_factory)
    assert (run.records_seen, run.records_added, run.records_changed) == (5, 3, 0)


def test_damaged_archive_fails_the_run(
    session_factory: SessionFactory, cve_list: CveList, collect: Collect
) -> None:
    cve_list.publish_archive(record(1001))
    url = archive_url(NOW.date())
    cve_list.files[url] = cve_list.files[url][:-200]
    assert collect() is CollectionResult.FAILED
    assert last_run(session_factory).error_summary == "The payload is not a CVE List archive."


@pytest.mark.case("S3-01.3")
def test_later_runs_read_only_what_changed(
    session_factory: SessionFactory, cve_list: CveList, collect: Collect
) -> None:
    cve_list.publish_archive(record(1001), record(1002))
    collect()
    cve_list.now += timedelta(days=1)
    cve_list.publish_changes(record(1002, title="New title", updated="2026-12-25"), record(1003))
    assert collect() is CollectionResult.SUCCEEDED
    assert cve_list.requested == [CHANGE_LOG_URL, record_url("CVE-2026-1002"), record_url("CVE-2026-1003")]
    run = last_run(session_factory)
    assert (run.records_seen, run.records_added, run.records_changed) == (2, 1, 1)
    assert stored(session_factory)["CVE-2026-1002"].name == "New title"


@pytest.mark.case("S3-01.6")
def test_later_runs_read_few_rows_from_the_database(
    engine: Engine, session_factory: SessionFactory, cve_list: CveList, collect: Collect
) -> None:
    unchanged = record(1002)
    cve_list.publish_archive(*(record(number) for number in range(1001, 1051)))
    collect()
    cve_list.now += timedelta(days=1)
    cve_list.publish_changes(record(1001, title="New title", updated="2026-12-25"), unchanged)
    rows_read: list[int] = []

    @event.listens_for(engine, "after_cursor_execute")
    def _count(_connection: Any, cursor: Any, *_rest: Any) -> None:
        if cursor.description is not None:
            rows_read.append(cursor.rowcount)

    assert collect() is CollectionResult.SUCCEEDED
    assert max(rows_read) == 2
    run = last_run(session_factory)
    assert (run.records_seen, run.records_added, run.records_changed) == (2, 0, 1)


def test_a_log_that_starts_too_late_means_a_new_archive(
    session_factory: SessionFactory, cve_list: CveList, collect: Collect
) -> None:
    cve_list.publish_archive(record(1001, updated="2026-12-24"))
    collect()
    cve_list.now += timedelta(days=40)
    cve_list.publish_changes(log_starts=NOW + timedelta(days=10))
    # Today's archive is not out yet, so yesterday's is used. It holds an older version of one record.
    cve_list.publish_archive(
        record(1001, title="Old", updated="2026-12-02"), record(1002), day=cve_list.now - timedelta(days=1)
    )
    assert collect() is CollectionResult.SUCCEEDED
    rows = stored(session_factory)
    assert (rows["CVE-2026-1001"].name, len(rows)) == ("Flaw 1001", 2)


def test_a_broken_record_does_not_stop_the_others(
    session_factory: SessionFactory, cve_list: CveList, collect: Collect
) -> None:
    broken = record(1001)
    del broken["containers"]["cna"]
    cve_list.publish_archive(broken, record(1002))
    assert collect() is CollectionResult.SUCCEEDED
    assert list(stored(session_factory)) == ["CVE-2026-1002"]
    assert last_run(session_factory).records_rejected == 1


@pytest.mark.case("S3-03.1")
def test_scores_of_two_providers_are_both_kept(
    client: TestClient, cve_list: CveList, collect: Collect
) -> None:
    cisa = {"providerMetadata": {"shortName": "CISA-ADP"}, "metrics": [cvss(9.8)]}
    cve_list.publish_archive(record(1001, metrics=[cvss(5.0, "3.0"), cvss(6.1, "4.0")], adp=[cisa]))
    collect()
    detail = client.get(f"{URL}/CVE-2026-1001").json()
    assert [(item["provider"], item["version"], item["score"]) for item in detail["record"]["scores"]] == [
        ("acme", "3.0", 5.0),
        ("acme", "4.0", 6.1),
        ("CISA-ADP", "3.1", 9.8),
    ]
    # The issuer's newest version comes first, even though another provider rates it higher.
    assert detail["score"] == {"provider": "acme", "version": "4.0", "score": 6.1, "severity": "medium"}


@pytest.mark.case("S3-03.2")
def test_a_missing_score_is_null_with_a_reason(
    client: TestClient, cve_list: CveList, collect: Collect
) -> None:
    cve_list.publish_archive(record(1001))
    collect()
    detail = client.get(f"{URL}/CVE-2026-1001").json()
    assert detail["score"] is None
    assert detail["kev"] is None
    assert detail["record"]["no_score_reason"] == "No provider in the CVE List has scored this CVE."
    assert client.get(f"{URL}/CVE-2026-1001/evidence").json() == []


@pytest.fixture
def searchable(cve_list: CveList, collect: Collect, kev: Kev) -> None:
    kev.collect(catalogue([entries(1)[0] | {"cveID": "CVE-2026-1001", "vulnerabilityName": "KEV name"}]))
    weak = {"problemTypes": [{"descriptions": [{"lang": "en", "cweId": "CWE-79"}]}]}
    cve_list.publish_archive(
        record(1001, "2026-12-01", metrics=[cvss(9.8)], **weak),
        record(1002, "2026-12-02", metrics=[cvss(9.1)], **weak),
        record(1003, "2026-12-03", metrics=[cvss(5.0)], **weak),
        record(1004, "2026-12-04", metrics=[cvss(9.0)], title="Unusual: 100% broken & odd"),
    )
    collect()


def ids(client: TestClient, **query: Any) -> list[str]:
    response = client.get(URL, params={"scope": "all"} | query)
    assert response.status_code == 200, response.text
    return [item["cve_id"].removeprefix("CVE-2026-") for item in response.json()["items"]]


@pytest.mark.case("S3-04.1")
@pytest.mark.usefixtures("searchable")
@pytest.mark.parametrize(
    ("search", "found"),
    [
        ("cve-2026-1002", ["1002"]),
        ("CVE-2026-100", ["1004", "1003", "1002", "1001"]),
        ("acme GATEWAY1003", ["1003"]),
        ("gatew", ["1004", "1003", "1002", "1001"]),
        ("long text 1002", ["1002"]),
        ("odd & broken!", ["1004"]),
        ("%", []),
        ("gateway | nothing", []),
    ],
)
def test_search_covers_all_cves(client: TestClient, search: str, found: list[str]) -> None:
    assert ids(client, search=search) == found


@pytest.mark.case("S3-04.2")
@pytest.mark.usefixtures("searchable")
def test_filters_for_all_cves_combine(client: TestClient) -> None:
    assert ids(client, severity="critical") == ["1004", "1002", "1001"]
    assert ids(client, severity="critical", cwe="CWE-79") == ["1002", "1001"]
    assert ids(client, severity="critical", cwe="CWE-79", published_from="2026-12-02") == ["1002"]
    assert ids(client, published_from="2026-12-02", published_to="2026-12-03") == ["1003", "1002"]
    assert ids(client, scope="exploited", severity="critical", cwe="CWE-79") == ["1001"]
    assert ids(client, scope="exploited", severity="medium") == []
    assert client.get(URL, params={"cwe": "79"}).status_code == 422


@pytest.mark.case("S3-04.3")
def test_first_page_is_fast_on_a_large_list(client: TestClient, engine: Engine) -> None:
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        connection.execute(text(LARGE_LIST))
        connection.execute(text("VACUUM ANALYZE cve_records"))
    filters = [
        {"severity": "critical"},
        {"cwe": "CWE-79"},
        {"search": "overflow"},
        {"search": "vendor7 overflow", "severity": "high"},
        {"cwe": "CWE-79", "severity": "medium", "published_from": "2020-01-01"},
    ]
    seconds = []
    for parameters in filters * 8:
        started = time.perf_counter()
        page = client.get(URL, params={"scope": "all"} | parameters).json()
        seconds.append(time.perf_counter() - started)
        assert page["total"] > 100
    assert quantiles(seconds, n=20)[-1] < 0.5


@pytest.mark.case("S3-04.4")
def test_rare_words_are_found_fast_on_a_large_list(client: TestClient, engine: Engine) -> None:
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        connection.execute(text(LARGE_LIST))
        connection.execute(text("VACUUM ANALYZE cve_records"))
    # These are the oldest records, so a walk from the newest one reads the whole list.
    for number in range(1, 6):
        with engine.connect() as connection:
            word = connection.scalar(text("SELECT md5(:number)"), {"number": str(number)})
        started = time.perf_counter()
        page = client.get(URL, params={"scope": "all", "search": word}).json()
        assert time.perf_counter() - started < 0.5
        assert [item["cve_id"] for item in page["items"]] == [f"CVE-2020-{100000 + number}"]


@pytest.mark.case("S3-04.5")
@pytest.mark.usefixtures("searchable")
def test_pages_of_a_search_keep_order_and_total(client: TestClient) -> None:
    def page(offset: int, **parameters: Any) -> tuple[list[str], int]:
        parameters |= {"scope": "all", "search": "gateway", "limit": 2, "offset": offset}
        body = client.get(URL, params=parameters).json()
        return [item["cve_id"][-4:] for item in body["items"]], body["total"]

    assert page(0) == (["1004", "1003"], 4)
    assert page(2) == (["1002", "1001"], 4)
    assert page(4) == ([], 4)
    assert page(0, severity="critical") == (["1004", "1002"], 3)
    assert page(0, ransomware_only=True)[1] == len(ids(client, search="gateway", ransomware_only=True))


@pytest.mark.usefixtures("searchable")
def test_exploited_list_shows_the_record_beside_the_kev_entry(client: TestClient) -> None:
    (item,) = client.get(URL).json()["items"]
    assert (item["name"], item["score"]["score"], item["kev"]["listed"]) == ("KEV name", 9.8, True)


@pytest.mark.case("S3-06.1")
def test_older_cves_stay_searchable_without_their_text(
    client: TestClient, cve_list: CveList, collect: Collect
) -> None:
    old = record(1001, "2020-01-01", metrics=[cvss(9.8)], title=None)
    cve_list.publish_archive(old, record(1002))
    collect(detail_window=timedelta(days=90))
    assert ids(client, search="gateway1001", severity="critical") == ["1001"]
    detail = client.get(f"{URL}/CVE-2026-1001").json()
    assert detail["name"] == "Long text about flaw 1001."
    assert detail["record"]["scores"][0]["score"] == 9.8
    for field in ("description", "affected", "references"):
        assert detail["record"][field] is None
    assert detail["record"]["record_url"] == "https://www.cve.org/CVERecord?id=CVE-2026-1001"
    assert client.get(f"{URL}/CVE-2026-1002").json()["record"]["description"]


@pytest.mark.case("S3-06.2")
def test_exploited_cves_keep_their_text(
    session_factory: SessionFactory, cve_list: CveList, collect: Collect, kev: Kev
) -> None:
    window = timedelta(days=90)
    first, second = record(1001, "2020-01-01"), record(1002, "2020-01-01")
    listed = [entries(1)[0] | {"cveID": "CVE-2026-1001"}]
    kev.collect(catalogue(listed))
    cve_list.publish_archive(first, second)
    collect(detail_window=window)
    rows = stored(session_factory)
    assert (rows["CVE-2026-1001"].description is None, rows["CVE-2026-1002"].description is None) == (
        False,
        True,
    )

    # CISA lists the other one later. Its record has not changed, but its text is now needed.
    kev.collect(catalogue([*listed, entries(1)[0] | {"cveID": "CVE-2026-1002"}]))
    cve_list.publish_changes(first, second)
    collect(detail_window=window)
    assert stored(session_factory)["CVE-2026-1002"].description == "Long text about flaw 1002."


@pytest.mark.case("S3-06.3")
def test_text_is_removed_when_a_cve_grows_old(
    session_factory: SessionFactory, cve_list: CveList, collect: Collect
) -> None:
    cve_list.publish_archive(record(1001, "2026-12-01"))
    collect(detail_window=timedelta(days=90))
    assert stored(session_factory)["CVE-2026-1001"].details
    cve_list.now += timedelta(days=90)
    cve_list.publish_changes(log_starts=NOW - timedelta(days=1))
    collect(detail_window=timedelta(days=90))
    row = stored(session_factory)["CVE-2026-1001"]
    assert (row.details, row.description, row.name) == (None, None, "Flaw 1001")


@pytest.mark.case("S3-06.4")
def test_a_full_database_stops_only_the_cve_list(
    session_factory: SessionFactory, cve_list: CveList, collect: Collect, kev: Kev
) -> None:
    cve_list.publish_archive(record(1001))
    assert collect(database_limit_mb=1) is CollectionResult.FAILED
    run = last_run(session_factory)
    assert run.error_code == "storage_limit"
    assert run.error_summary is not None
    assert run.error_summary.endswith("above the limit of 1 MB set for this source.")
    assert stored(session_factory) == {}
    assert kev.collect(catalogue(entries(1))) is CollectionResult.SUCCEEDED
