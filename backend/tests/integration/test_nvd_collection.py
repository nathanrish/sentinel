import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from itertools import pairwise

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, delete, update
from tests.cve_data import CveList, recorded_records
from tests.nvd_data import NvdApi, record

from sentinel.ingestion import nvd_collection
from sentinel.ingestion.adapters import nvd
from sentinel.ingestion.adapters.cve_list import parse_record
from sentinel.ingestion.cve_collection import CveCollector, CveListOptions
from sentinel.ingestion.domain import FetchError
from sentinel.ingestion.nvd_collection import NvdCollector
from sentinel.ingestion.runs import CollectionResult
from sentinel.platform.db import SessionFactory
from sentinel.provenance.models import SourceRun

URL = "/api/v1/vulnerabilities"
START = datetime(2026, 1, 10, 12, tzinfo=UTC)
CVE_IDS = [f"CVE-2026-100{number}" for number in range(5)]


class Clock:
    now = START

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture(autouse=True)
def small_pages(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(nvd, "PAGE_SIZE", 2)


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def api() -> NvdApi:
    api = NvdApi()
    api.publish(*(record(cve_id, START - timedelta(days=1)) for cve_id in CVE_IDS))
    return api


@pytest.fixture
def collect(engine: Engine, api: NvdApi, clock: Clock) -> Callable[[], CollectionResult]:
    def run() -> CollectionResult:
        api.pages.clear()
        api.ranges.clear()
        return NvdCollector(engine, api, clock=clock).collect()

    return run


@pytest.fixture
def status(client: TestClient, engine: Engine) -> Callable[[str], str | None]:
    """The status that the API gives for a CVE that the CVE List has too."""
    cve_list = CveList()
    template = recorded_records()[0]
    cve_list.publish_archive(
        *(template | {"cveMetadata": template["cveMetadata"] | {"cveId": cve_id}} for cve_id in CVE_IDS)
    )
    CveCollector(engine, cve_list, CveListOptions(), clock=lambda: cve_list.now).collect()

    def read(cve_id: str) -> str | None:
        analysis = client.get(f"{URL}/{cve_id}").json()["nvd"]
        return analysis and analysis["status"]

    return read


def fail_after(api: NvdApi, requests: int) -> None:
    remaining = iter(range(requests))

    def check() -> None:
        if next(remaining, None) is None:
            raise FetchError("The source answered HTTP 503.", 503)

    api.before_fetch = check


@pytest.mark.case("S3-02.6")
def test_first_load_goes_on_where_it_stopped(
    collect: Callable[[], CollectionResult], api: NvdApi, status: Callable[[str], str | None]
) -> None:
    fail_after(api, 2)
    assert collect() is CollectionResult.FAILED
    assert [status(cve_id) for cve_id in CVE_IDS] == ["Analyzed"] * 4 + [None]
    api.before_fetch = lambda: None
    assert collect() is CollectionResult.SUCCEEDED
    assert api.pages == [4]
    assert status(CVE_IDS[4]) == "Analyzed"


def test_change_during_the_first_load_is_read_after_it(
    collect: Callable[[], CollectionResult], api: NvdApi, clock: Clock, status: Callable[[str], str | None]
) -> None:
    fail_after(api, 2)
    collect()
    api.before_fetch = lambda: None
    api.publish(record(CVE_IDS[0], START + timedelta(hours=1), "Modified"))
    clock.now += timedelta(hours=6)
    assert collect() is CollectionResult.SUCCEEDED
    assert status(CVE_IDS[0]) == "Modified"


@pytest.mark.case("S3-02.2")
def test_long_gap_is_split_into_allowed_ranges_without_gaps(
    collect: Callable[[], CollectionResult], api: NvdApi, clock: Clock, status: Callable[[str], str | None]
) -> None:
    collect()
    for days, cve_id in zip((1, 119, 120, 121, 299), CVE_IDS, strict=True):
        api.publish(record(cve_id, START + timedelta(days=days), "Modified"))
    clock.now += timedelta(days=300)
    assert collect() is CollectionResult.SUCCEEDED

    ranges = sorted(set(api.ranges))
    assert len(ranges) == 3
    assert ranges[0][0] <= START
    assert ranges[-1][1] == clock.now
    assert all(last - first <= timedelta(days=120) for first, last in ranges)
    assert all(earlier[1] == later[0] for earlier, later in pairwise(ranges))
    assert {status(cve_id) for cve_id in CVE_IDS} == {"Modified"}


def test_range_with_very_many_changes_is_made_shorter(
    collect: Callable[[], CollectionResult], api: NvdApi, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(nvd_collection, "_MOST_PAGES", 1)
    collect()
    for hours, cve_id in enumerate(CVE_IDS):
        api.publish(record(cve_id, START + timedelta(hours=1 + 2 * hours), "Modified"))
    clock.now += timedelta(hours=12)
    fail_after(api, 6)
    assert collect() is CollectionResult.FAILED
    # What was read before the failure is not read again, but for a short overlap.
    api.before_fetch = lambda: None
    assert collect() is CollectionResult.SUCCEEDED
    assert min(first for first, _ in api.ranges) > START


def test_record_that_leaves_the_range_hides_no_other(
    collect: Callable[[], CollectionResult], api: NvdApi, clock: Clock, status: Callable[[str], str | None]
) -> None:
    collect()
    changed = [record(cve_id, START + timedelta(hours=1), "Modified") for cve_id in CVE_IDS]
    api.publish(*changed)
    clock.now += timedelta(hours=6)

    def change_first_record_again() -> None:
        if len(api.pages) == 2:
            api.publish(record(CVE_IDS[0], clock.now + timedelta(minutes=1), "Modified"))

    api.before_fetch = change_first_record_again
    assert collect() is CollectionResult.SUCCEEDED
    assert [status(cve_id) for cve_id in CVE_IDS[1:]] == ["Modified"] * 4


def test_nvd_is_asked_at_most_every_two_hours(
    collect: Callable[[], CollectionResult], api: NvdApi, clock: Clock
) -> None:
    collect()
    clock.now += timedelta(minutes=119)
    assert collect() is CollectionResult.SUCCEEDED
    assert api.pages == []
    clock.now += timedelta(minutes=1)
    collect()
    assert api.pages == [0]


def test_incomplete_page_fails_the_run(collect: Callable[[], CollectionResult], api: NvdApi) -> None:
    complete = api.fetch
    api.fetch = lambda url: complete(url).replace(b'"totalResults": 5', b'"totalResults": 9')  # type: ignore[method-assign]
    assert collect() is CollectionResult.FAILED


@pytest.mark.case("S3-02.4")
def test_cve_list_still_works_when_nvd_is_down(
    *,
    collect: Callable[[], CollectionResult],
    api: NvdApi,
    clock: Clock,
    client: TestClient,
    status: Callable[[str], str | None],
    session_factory: SessionFactory,
) -> None:
    collect()
    with session_factory.begin() as session:
        old = datetime.now(UTC) - timedelta(days=3)
        session.execute(
            update(SourceRun).where(SourceRun.source_id == "nvd").values(started_at=old, finished_at=old)
        )
    clock.now += timedelta(hours=6)
    fail_after(api, 0)
    assert collect() is CollectionResult.FAILED

    found = client.get(URL, params={"scope": "all", "search": CVE_IDS[0]}).json()
    assert [item["cve_id"] for item in found["items"]] == [CVE_IDS[0]]
    assert status(CVE_IDS[0]) == "Analyzed"
    source = next(item for item in client.get("/api/v1/sources").json() if item["id"] == "nvd")
    assert source["freshness"] == "stale"


def test_missing_score_has_a_reason(
    collect: Callable[[], CollectionResult],
    api: NvdApi,
    client: TestClient,
    status: Callable[[str], str | None],
) -> None:
    api.publish(record(CVE_IDS[0], START, "Awaiting Analysis", score=None))
    collect()
    waiting, analysed = (client.get(f"{URL}/{cve_id}").json()["nvd"] for cve_id in CVE_IDS[:2])
    assert waiting["scores"] == []
    assert "Awaiting Analysis" in waiting["no_score_reason"]
    assert analysed["no_score_reason"] is None
    assert analysed["scores"][0]["provider"] == "NVD"
    assert analysed["record_url"] == f"https://nvd.nist.gov/vuln/detail/{CVE_IDS[1]}"


@pytest.mark.case("S3-02.5")
def test_nvd_fills_in_a_score_that_the_cve_list_lacks(
    collect: Callable[[], CollectionResult], engine: Engine, api: NvdApi, client: TestClient
) -> None:
    template = next(item for item in recorded_records() if parse_record(json.dumps(item).encode()).scores)
    scored, unscored, late = CVE_IDS[:3]
    issuer = template["containers"]["cna"]["providerMetadata"]["shortName"]
    bare = {"cna": {"providerMetadata": {"shortName": issuer}}}
    records = {
        cve_id: template | {"cveMetadata": template["cveMetadata"] | {"cveId": cve_id}} | changes
        for cve_id, changes in ((scored, {}), (unscored, {"containers": bare}), (late, {"containers": bare}))
    }
    cve_list = CveList()

    def load(*cve_ids: str) -> None:
        cve_list.publish_archive(*(records[cve_id] for cve_id in cve_ids))
        CveCollector(engine, cve_list, CveListOptions(), clock=lambda: cve_list.now).collect()

    load(scored, unscored)
    collect()
    # The order in which the two sources report a CVE makes no difference.
    with engine.begin() as connection:
        connection.execute(delete(SourceRun).where(SourceRun.source_id == "cve-list"))
    load(late)

    def providers(**query: str) -> dict[str, str]:
        items = client.get(URL, params={"scope": "all"} | query).json()["items"]
        return {item["cve_id"]: item["score"]["provider"] for item in items}

    found = providers()
    assert found.pop(scored) != "NVD"
    assert found == {unscored: "NVD", late: "NVD"}
    assert providers(severity="critical").items() >= found.items()
    assert providers(cwe="CWE-79").keys() == {scored, unscored, late}
