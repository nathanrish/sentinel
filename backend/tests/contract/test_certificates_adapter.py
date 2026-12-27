import socket
from datetime import UTC, datetime
from typing import Any

import pytest
from tests.certificate_data import EXCERPT, certificate_list, entry, sha1

from sentinel.ingestion.adapters.sslbl import parse_certificates
from sentinel.ingestion.domain import MalformedPayloadError, PartialPayloadError


@pytest.mark.case("G6-01.4")
def test_the_recorded_list_is_read_in_full() -> None:
    file = parse_certificates(EXCERPT.read_bytes())
    assert (file.version, file.released_at) == (
        "2026-12-02 10:33:06",
        datetime(2026, 12, 2, 10, 33, 6, tzinfo=UTC),
    )
    assert file.rejected == ()
    assert {record.value.reason: record.value.family for record in file.records} == {
        "PureRAT C&C": "PureRAT",
        "Vidar C&C": "Vidar",
        "CobaltStrike C&C": "CobaltStrike",
        "Quakbot C&C": "Quakbot",
        "Dridex C&C": "Dridex",
        "ConnectWise malware distribution": "ConnectWise",
        "ZeuS MITM": "ZeuS",
        # These name no family.
        "Malware C&C": None,
        "Sinkhole": None,
        "doxbin.cy": None,
        "FIN7": None,
    }
    newest = file.records[0].value
    assert (newest.sha1, newest.listed_at) == (
        "50651a66977ae38a8f2c99440d2d80d11f691eb4",
        datetime(2026, 12, 2, 10, 33, 6, tzinfo=UTC),
    )


@pytest.mark.case("G6-01.4")
@pytest.mark.parametrize(
    "broken",
    [
        entry(2, ""),
        entry(2, "Vidar C&C", listed_at="yesterday"),
        entry(2, "Vidar C&C") + ",more",
        "2026-12-01 10:00:00,not-a-fingerprint,Vidar C&C",
        "2026-12-01 10:00:00",
        entry(1, "Another reason"),
    ],
)
def test_a_malformed_entry_is_rejected_alone(broken: str) -> None:
    file = parse_certificates(certificate_list(entry(1, "Vidar C&C"), broken))
    assert ([record.record_id for record in file.records], len(file.rejected)) == ([sha1(1)], 1)


@pytest.mark.case("G6-01.4")
@pytest.mark.parametrize("content", [b"<html>", b"\xff\xfe", b""])
def test_another_file_is_refused(content: bytes) -> None:
    with pytest.raises(MalformedPayloadError):
        parse_certificates(content)


@pytest.mark.case("G6-01.4")
@pytest.mark.parametrize(
    "content",
    [
        certificate_list(entry(1, "Vidar C&C")).rsplit(b"\r\n", 1)[0],
        certificate_list(entry(1, "Vidar C&C"), count=2),
        certificate_list(),
    ],
)
def test_a_cut_file_is_refused(content: bytes) -> None:
    with pytest.raises(PartialPayloadError):
        parse_certificates(content)


@pytest.mark.case("G6-01.3")
def test_nothing_in_the_list_is_looked_up(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_: Any, **__: Any) -> None:
        raise AssertionError("An indicator was used as an address.")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    (record,) = parse_certificates(certificate_list(entry(1, "https://evil.test/a C&C"))).records
    assert record.value.family == "https://evil.test/a"
