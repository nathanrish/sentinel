from datetime import UTC, datetime

import pytest
from tests.mapping_data import EXCERPT, edition, mapping

from sentinel.ingestion.adapters.ctid_mappings import parse_mappings
from sentinel.ingestion.domain import MalformedPayloadError
from sentinel.intelligence.domain import TechniqueClaimType


@pytest.mark.case("G2-03.1")
def test_recorded_mappings_are_read_with_their_reports() -> None:
    file = parse_mappings(EXCERPT.read_bytes())
    assert file.version == "KEV of 07/28/2025, ATT&CK 16.1"
    assert file.released_at == datetime(2025, 8, 28, tzinfo=UTC)
    claims = [record.value for record in file.records]
    assert [(claim.technique_id, claim.type) for claim in claims[:3]] == [
        ("T1190", TechniqueClaimType.EXPLOITATION),
        ("T1059", TechniqueClaimType.PRIMARY_IMPACT),
        ("T1005", TechniqueClaimType.SECONDARY_IMPACT),
    ]
    assert claims[0].comment.startswith("This vulnerability is exploited by sending a crafted XML document")
    assert len(claims[0].report_urls) == 2

    # The source has two addresses in one text, an entry without a comment, and one without a report.
    by_cve = {claim.cve_id: claim for claim in claims}
    assert [url.split("/")[2] for url in by_cve["CVE-2025-2783"].report_urls] == [
        "fidelissecurity.com",
        "www.bleepingcomputer.com",
    ]
    assert by_cve["CVE-2025-21480"].comment == ""
    (rejected,) = file.rejected
    assert rejected.record_id == "CVE-2015-3043 exploitation_technique T1189"
    assert rejected.reason == "invalid fields: references"


@pytest.mark.case("G2-03.1")
@pytest.mark.parametrize(
    "changes",
    [
        {"capability_id": "CVE-1"},
        {"attack_object_id": "TA0001"},
        {"mapping_type": "uncategorized"},
        {"references": None},
    ],
)
def test_a_malformed_mapping_is_rejected_alone(changes: dict[str, object]) -> None:
    file = parse_mappings(
        edition(mapping("CVE-2026-0001", "T1190"), mapping("CVE-2026-0002", "T1190", **changes))
    )
    assert (len(file.records), len(file.rejected)) == (1, 1)


@pytest.mark.case("G2-03.1")
@pytest.mark.parametrize("content", [b"<html>", b"{}", edition()])
def test_another_file_is_refused(content: bytes) -> None:
    with pytest.raises(MalformedPayloadError):
        parse_mappings(content)
