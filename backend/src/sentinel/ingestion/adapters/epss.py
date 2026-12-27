"""Reads the daily files of the Exploit Prediction Scoring System (EPSS).

Format: https://www.first.org/epss/data_stats
"""

import re
import zlib
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime

from sentinel.ingestion.domain import MalformedPayloadError, PartialPayloadError, RejectedRecord
from sentinel.intelligence.domain import EPSS_SOURCE_ID

SOURCE_ID = EPSS_SOURCE_ID
SOURCE_NAME = "Exploit Prediction Scoring System (EPSS), FIRST"
HOMEPAGE_URL = "https://www.first.org/epss"
LICENCE = "FIRST EPSS Usage Agreement"

_FILES_URL = "https://epss.empiricalsecurity.com/epss_scores"
CURRENT_URL = f"{_FILES_URL}-current.csv.gz"

_MAX_BYTES = 128 * 1024 * 1024
_HEADER = re.compile(r"#model_version:(?P<model>[^,]+),score_date:(?P<date>[^,]+)")
_COLUMNS = "cve,epss,percentile"
_ROW = re.compile(r"(CVE-\d{4}-\d{4,}),([^,]+),([^,]+)")


def file_url(day: date) -> str:
    return f"{_FILES_URL}-{day}.csv.gz"


@dataclass(frozen=True, slots=True)
class ScoreFile:
    day: date
    model_version: str
    # Score and percentile by CVE ID.
    scores: Mapping[str, tuple[float, float]]
    rejected: tuple[RejectedRecord, ...]


def parse_file(content: bytes) -> ScoreFile:
    lines = _decompress(content).splitlines()
    header = _HEADER.fullmatch(lines[0]) if lines else None
    if header is None or lines[1:2] != [_COLUMNS]:
        raise MalformedPayloadError("The payload is not a daily EPSS file.")
    try:
        day = datetime.fromisoformat(header["date"]).date()
    except ValueError as error:
        raise MalformedPayloadError("The EPSS file has no valid date.") from error
    scores: dict[str, tuple[float, float]] = {}
    rejected = []
    for line in lines[2:]:
        row = _ROW.fullmatch(line)
        try:
            if row is None:
                raise ValueError("The row does not hold a CVE ID and two numbers.")
            scores[row[1]] = (_share(row[2]), _share(row[3]))
        except ValueError as error:
            rejected.append(RejectedRecord(row[1] if row else None, str(error)))
    if not scores:
        raise PartialPayloadError("The EPSS file holds no valid scores.")
    return ScoreFile(day, header["model"], scores, tuple(rejected))


def _share(text: str) -> float:
    value = float(text)
    if not 0 <= value <= 1:
        raise ValueError(f"{value} is not between 0 and 1.")
    return value


def _decompress(content: bytes) -> str:
    # Files of 2023 hold the header and the scores as two gzip members, one after the other.
    text = bytearray()
    while content:
        reader = zlib.decompressobj(wbits=zlib.MAX_WBITS | 16)
        try:
            text += reader.decompress(content, _MAX_BYTES - len(text))
        except zlib.error as error:
            raise MalformedPayloadError("The payload is not a daily EPSS file.") from error
        if not reader.eof or len(text) >= _MAX_BYTES:
            raise PartialPayloadError("The EPSS file is incomplete or too large.")
        content = reader.unused_data
    try:
        return text.decode()
    except UnicodeDecodeError as error:
        raise MalformedPayloadError("The payload is not a daily EPSS file.") from error
