import json
from datetime import UTC, date, datetime

import pytest
from tests.kev_data import catalogue, entries, recorded_catalogue

from sentinel.ingestion.adapters.kev import parse_kev
from sentinel.ingestion.domain import MalformedPayloadError, PartialPayloadError


@pytest.mark.case("S1-02.1")
def test_recorded_catalogue_is_read_in_full() -> None:
    parsed = parse_kev(recorded_catalogue())

    assert parsed.version == "2026.12.23"
    assert parsed.released_at == datetime(2026, 12, 23, 17, 48, 1, 474500, tzinfo=UTC)
    assert len(parsed.records) == 1867
    assert parsed.rejected == ()
    newest = parsed.records[0].value
    assert newest.cve_id == "CVE-2026-156442"
    assert newest.vendor == "Quantum"
    assert newest.date_added == date(2026, 12, 23)
    assert newest.due_date == date(2026, 12, 26)
    assert newest.cwes == ("CWE-89",)
    assert sum(record.value.known_ransomware_use is True for record in parsed.records) == 366


@pytest.mark.case("S1-02.2")
@pytest.mark.parametrize("content", [b"<html>Unavailable</html>", b"", b"[]", b'{"count": 0}'])
def test_other_content_is_malformed(content: bytes) -> None:
    with pytest.raises(MalformedPayloadError):
        parse_kev(content)


@pytest.mark.case("S1-02.3")
def test_wrong_count_is_partial() -> None:
    with pytest.raises(PartialPayloadError, match="declares 3 entries but holds 2"):
        parse_kev(catalogue(entries(2), count=3))


@pytest.mark.case("S1-02.4")
def test_invalid_entries_are_reported_and_the_rest_continue() -> None:
    good, bad_date, repeated = entries(3)
    bad_date["dateAdded"] = "soon"
    repeated["cveID"] = good["cveID"]

    parsed = parse_kev(catalogue([good, bad_date, repeated]))

    assert [record.record_id for record in parsed.records] == [good["cveID"]]
    assert [(item.record_id, item.reason) for item in parsed.rejected] == [
        (bad_date["cveID"], "invalid fields: dateAdded"),
        (good["cveID"], "repeated in the catalogue"),
    ]


@pytest.mark.case("S1-02.5")
def test_unknown_fields_stay_in_the_raw_record() -> None:
    entry = entries(1)[0] | {"addedLater": {"nested": True}}
    record = parse_kev(catalogue([entry])).records[0]
    assert record.payload == json.loads(json.dumps(entry))


@pytest.mark.case("S1-02.6")
@pytest.mark.parametrize("stated", ["Unknown", None])
def test_unstated_values_are_unknown(stated: str | None) -> None:
    entry = entries(1)[0]
    del entry["knownRansomwareCampaignUse"], entry["cwes"], entry["dueDate"]
    if stated:
        entry["knownRansomwareCampaignUse"] = stated

    value = parse_kev(catalogue([entry])).records[0].value

    assert value.known_ransomware_use is None
    assert value.cwes == ()
    assert value.due_date is None
