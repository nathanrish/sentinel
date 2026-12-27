import gzip
from datetime import date
from pathlib import Path

import pytest
from tests.epss_data import score_file

from sentinel.ingestion.adapters.epss import parse_file
from sentinel.ingestion.domain import MalformedPayloadError, PartialPayloadError

# The first rows of a real file, and five others.
RECORDED = Path(__file__).parent / "fixtures/epss-2026-12-24.csv"
DAY = date(2026, 12, 24)


@pytest.mark.case("S4-01.1")
def test_date_and_model_come_from_the_header() -> None:
    file = parse_file(gzip.compress(RECORDED.read_bytes()))
    assert (file.day, file.model_version) == (DAY, "v2026.06.15")
    assert len(file.scores) == 15
    assert file.scores["CVE-1999-0001"] == (0.04753, 0.92364)
    assert file.rejected == ()


@pytest.mark.case("S4-01.4")
@pytest.mark.parametrize("value", ["1.2", "-0.1", "nan", "high"])
def test_impossible_score_is_rejected_and_reported(value: str) -> None:
    good, bad = "CVE-2026-1001,0.5,0.9", f"CVE-2026-1002,{value},0.9"
    content = f"#model_version:v1,score_date:2026-12-24T12:00:20Z\ncve,epss,percentile\n{good}\n{bad}\nodd\n"
    file = parse_file(gzip.compress(content.encode()))
    assert list(file.scores) == ["CVE-2026-1001"]
    assert [item.record_id for item in file.rejected] == ["CVE-2026-1002", None]


@pytest.mark.parametrize(
    ("content", "error"),
    [
        (b"not compressed", MalformedPayloadError),
        (gzip.compress(b""), MalformedPayloadError),
        (gzip.compress(b"cve,epss\nCVE-2021-1001,0.5\n"), MalformedPayloadError),
        (gzip.compress(b"#model_version:v1,score_date:soon\ncve,epss,percentile\n"), MalformedPayloadError),
        (score_file(DAY, {}), PartialPayloadError),
        (score_file(DAY, {"CVE-2026-1001": 0.5})[:-9], PartialPayloadError),
    ],
)
def test_other_content_is_refused(content: bytes, error: type[Exception]) -> None:
    with pytest.raises(error):
        parse_file(content)


def test_file_in_two_gzip_members_is_read_whole() -> None:
    """The files of 2023 were written this way."""
    header, rest = RECORDED.read_bytes().split(b"\n", 1)

    file = parse_file(gzip.compress(header + b"\n") + gzip.compress(rest))

    assert file == parse_file(gzip.compress(RECORDED.read_bytes()))
