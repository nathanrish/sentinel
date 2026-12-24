import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from tests.nvd_data import record

from sentinel.ingestion.adapters.nvd import page_url, parse_page
from sentinel.ingestion.domain import MalformedPayloadError
from sentinel.intelligence.domain import CvssScore

# Four records of NVD, without their texts and links.
RECORDED = Path(__file__).parent / "fixtures/nvd-2026-12-24-excerpt.json"
MOMENT = datetime(2026, 12, 24, 10, tzinfo=UTC)


def page(*items: dict[str, Any]) -> bytes:
    content = {
        "format": "NVD_CVE",
        "totalResults": len(items),
        "vulnerabilities": [{"cve": item} for item in items],
    }
    return json.dumps(content).encode()


@pytest.mark.case("S3-02.3")
def test_record_that_nvd_has_not_analysed_keeps_its_status_and_gets_no_score() -> None:
    result = parse_page(RECORDED.read_bytes())
    analysed, *others = result.analyses
    assert (result.total, result.size, result.rejected) == (4, 4, ())
    assert [item.status for item in others] == ["Awaiting Analysis", "Received", "Rejected"]
    # One of these repeats a score of its issuer, which is not NVD's.
    assert all(item.scores == () for item in others)
    assert analysed.status == "Analyzed"
    assert analysed.updated_at == datetime(2026, 12, 23, 20, 24, 31, 750000, UTC)


def test_only_scores_and_weaknesses_of_nvd_itself_are_kept() -> None:
    analysed = parse_page(RECORDED.read_bytes()).analyses[0]
    assert analysed.scores == (
        CvssScore("NVD", "3.1", 9.8, "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"),
        CvssScore("NVD", "2.0", 5.0, "AV:N/AC:L/Au:N/C:N/I:N/A:P"),
    )
    named, unnamed = parse_page(
        page(record("CVE-2026-1001", MOMENT), record("CVE-2026-1002", MOMENT, cwe="NVD-CWE-noinfo"))
    ).analyses
    assert (named.cwe_ids, unnamed.cwe_ids) == (("CWE-79",), ())


def test_impossible_record_is_rejected_and_reported() -> None:
    result = parse_page(page(record("CVE-2026-1001", MOMENT), record("CVE-2026-1002", MOMENT, score=11)))
    assert [item.cve_id for item in result.analyses] == ["CVE-2026-1001"]
    assert [item.record_id for item in result.rejected] == ["CVE-2026-1002"]
    assert result.size == 2


@pytest.mark.parametrize("content", [b"<html>", b"{}", b'{"format": "OTHER"}'])
def test_other_content_is_refused(content: bytes) -> None:
    with pytest.raises(MalformedPayloadError):
        parse_page(content)


def test_range_is_given_in_utc() -> None:
    url = page_url(2000, (MOMENT, MOMENT))
    assert "startIndex=2000" in url
    assert "lastModStartDate=2026-12-24T10%3A00%3A00.000Z" in url
