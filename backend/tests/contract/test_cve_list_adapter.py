from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from sentinel.ingestion.adapters.cve_list import archive_url, parse_change_log, parse_record, record_url
from sentinel.ingestion.domain import MalformedPayloadError
from sentinel.intelligence.domain import CveRecord, CvssScore, Severity, Weakness, main_score

RECORDS = Path(__file__).parent / "fixtures/cve"


def recorded(cve_id: str) -> CveRecord:
    return parse_record((RECORDS / f"{cve_id}.json").read_bytes())


@pytest.mark.case("S3-01.1")
def test_published_record() -> None:
    record = recorded("CVE-2025-23991")
    assert (record.cve_id, record.rejected, record.issuer) == ("CVE-2025-23991", False, "Patchstack")
    assert record.title is not None
    assert record.title.startswith("WordPress Product Size Charts Plugin")
    assert record.published_at == datetime(2025, 1, 24, 15, 31, 40, 985000, tzinfo=UTC)
    assert record.updated_at == datetime(2026, 4, 28, 16, 11, 27, 382000, tzinfo=UTC)
    assert record.weaknesses == (Weakness("Patchstack", "CWE-862"),)
    main = main_score(record.issuer, record.scores, nvd=None)
    assert main is not None
    assert (main.score, main.severity) == (4.3, Severity.MEDIUM)


@pytest.mark.case("S3-01.1")
def test_rejected_record() -> None:
    record = recorded("CVE-2019-18701")
    assert record.rejected
    assert record.description.startswith("DO NOT USE THIS CANDIDATE NUMBER")
    assert (record.scores, record.affected) == ((), ())


@pytest.mark.case("S3-01.1")
def test_minimal_record() -> None:
    record = recorded("CVE-1999-0001")
    assert (record.title, record.scores, record.weaknesses) == (None, (), ())
    assert record.description.startswith("ip_input.c in BSD-derived TCP/IP")
    assert len(record.references) == 2


@pytest.mark.parametrize("content", [b"[]", b"not json", b'{"cveMetadata": {"cveId": "CVE-1"}}'])
def test_broken_record_is_refused(content: bytes) -> None:
    with pytest.raises(ValueError, match="invalid fields"):
        parse_record(content)


@pytest.mark.case("S3-01.4")
def test_values_added_by_cisa_are_credited_to_cisa() -> None:
    record = recorded("CVE-2026-35458")
    assert [(score.provider, score.version, score.score) for score in record.scores] == [
        ("GitHub_M", "4.0", 8.7),
        ("CISA-ADP", "3.1", 9.8),
    ]
    assert main_score(record.issuer, record.scores, nvd=None) == record.scores[0]

    added = recorded("CVE-2024-33781")
    assert added.issuer == "mitre"
    assert added.weaknesses == (Weakness("CISA-ADP", "CWE-125"),)
    assert [(item["provider"], item["product"]) for item in added.affected] == [
        ("mitre", "n/a"),
        ("CISA-ADP", "mp-spdz"),
    ]
    main = main_score(added.issuer, added.scores, nvd=None)
    assert main is not None
    assert main.provider == "CISA-ADP"


@pytest.mark.case("S3-05.1")
def test_version_states_stay_distinct() -> None:
    commits, releases = recorded("CVE-2026-98280").affected
    assert commits["default_status"] == "unaffected"
    assert commits["versions"][0]["status"] == "affected"
    assert releases["default_status"] == "affected"
    assert releases["versions"][:3] == [
        {"version": "6.19", "status": "affected"},
        {"version": "0", "status": "unaffected", "less_than": "6.19", "type": "semver"},
        {"version": "7.2.8", "status": "unaffected", "less_than_or_equal": "7.2.*", "type": "semver"},
    ]
    (plugin,) = recorded("CVE-2025-23991").affected
    assert plugin["versions"][0]["changes"] == [{"at": "2.4.6", "status": "unaffected"}]
    # The schema says that a missing default means unknown, not unaffected.
    assert recorded("CVE-2026-35458").affected[0]["default_status"] == "unknown"


@pytest.mark.parametrize(
    ("version", "score", "severity"),
    [
        ("2.0", 10, "high"),
        ("2.0", 0, "low"),
        ("3.1", 10, "critical"),
        ("4.0", 8.9, "high"),
        ("3.0", 3.9, "low"),
        ("3.1", 0, "none"),
    ],
)
def test_severity_follows_the_cvss_version(version: str, score: float, severity: str) -> None:
    assert CvssScore("x", version, score, "").severity == severity


def test_addresses() -> None:
    assert record_url("CVE-2026-139945").endswith("/cves/2026/139xxx/CVE-2026-139945.json")
    assert record_url("CVE-1999-0001").endswith("/cves/1999/0xxx/CVE-1999-0001.json")
    assert archive_url(date(2026, 12, 24)).endswith(
        "/cve_2026-12-24_0000Z/2026-12-24_all_CVEs_at_midnight.zip.zip"
    )
    with pytest.raises(ValueError, match="is not a CVE ID"):
        record_url("../secret")


def test_change_log() -> None:
    log = b"""[
        {"fetchTime": "2026-12-24T09:00:00Z", "new": [{"cveId": "CVE-2026-0003"}], "updated": []},
        {"fetchTime": "2026-12-24T08:00:00Z", "new": [], "updated": [{"cveId": "CVE-2026-0002"}]},
        {"fetchTime": "2026-12-24T07:00:00Z", "new": [{"cveId": "CVE-2026-0001"}], "updated": []}
    ]"""
    changes = parse_change_log(log, since=datetime(2026, 12, 24, 7, tzinfo=UTC))
    assert changes is not None
    assert changes.cve_ids == {"CVE-2026-0002", "CVE-2026-0003"}
    assert changes.newest == datetime(2026, 12, 24, 9, tzinfo=UTC)
    assert parse_change_log(log, since=datetime(2026, 12, 24, 6, tzinfo=UTC)) is None
    with pytest.raises(MalformedPayloadError):
        parse_change_log(b"<html>", since=datetime(2026, 12, 24, tzinfo=UTC))
