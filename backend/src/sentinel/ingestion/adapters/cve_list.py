"""Reads the CVE List: its daily archive, its change log and its records.

Formats: https://github.com/CVEProject/cvelistV5 and https://github.com/CVEProject/cve-schema
"""

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import PurePosixPath
from typing import Annotated, Any

from pydantic import AfterValidator, AwareDatetime, BaseModel, Field, ValidationError
from stream_unzip import UnzipError, stream_unzip

from sentinel.ingestion.domain import MalformedPayloadError
from sentinel.intelligence.domain import CVE_LIST_SOURCE_ID, CveRecord, CvssScore, Weakness

SOURCE_ID = CVE_LIST_SOURCE_ID
SOURCE_NAME = "CVE List"
HOMEPAGE_URL = "https://github.com/CVEProject/cvelistV5"
LICENCE = "CVE Program Terms of Use"

_FILES_URL = "https://raw.githubusercontent.com/CVEProject/cvelistV5/main/cves"
CHANGE_LOG_URL = f"{_FILES_URL}/deltaLog.json"

_CVE_ID = re.compile(r"CVE-(\d{4})-(\d{4,})")
_CVSS_KEYS = ("cvssV4_0", "cvssV3_1", "cvssV3_0", "cvssV2_0")
# Holds only links that the CVE Program copied from older records.
_COPIED_CONTAINER = "CVE"


def archive_url(day: date) -> str:
    release = f"cve_{day}_0000Z"
    return f"{HOMEPAGE_URL}/releases/download/{release}/{day}_all_CVEs_at_midnight.zip.zip"


def changes_url(day: date) -> str:
    """The records that changed on a day, as they were at its end. There since July 2023."""
    return f"{HOMEPAGE_URL}/releases/download/cve_{day}_at_end_of_day/{day}_delta_CVEs_at_end_of_day.zip"


def is_cve_id(text: str) -> bool:
    return _CVE_ID.fullmatch(text) is not None


def record_url(cve_id: str) -> str:
    match = _CVE_ID.fullmatch(cve_id)
    if match is None:
        raise ValueError(f"{cve_id!r} is not a CVE ID")
    year, number = match.groups()
    return f"{_FILES_URL}/{year}/{number[:-3]}xxx/{cve_id}.json"


def _assume_utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


# Older records state times without a zone. The CVE Program works in UTC.
_Time = Annotated[datetime, AfterValidator(_assume_utc)]


def _without_nul(value: str) -> str:
    """PostgreSQL cannot store the NUL character."""
    return value.replace("\0", "")


_Text = Annotated[str, AfterValidator(_without_nul)]


class _LocalText(BaseModel):
    lang: str
    value: _Text


class _Provider(BaseModel):
    name: _Text = Field(alias="shortName", default="unknown")


class _Cvss(BaseModel):
    version: str
    score: float = Field(alias="baseScore", ge=0, le=10)
    vector: _Text = Field(alias="vectorString")


class _ProblemDescription(BaseModel):
    cwe_id: _Text | None = Field(alias="cweId", default=None)


class _ProblemType(BaseModel):
    descriptions: list[_ProblemDescription] = []


class _Reference(BaseModel):
    url: _Text


class _StatusChange(BaseModel):
    at: _Text
    status: str


class _Version(BaseModel):
    version: _Text = ""
    status: str
    less_than: _Text | None = Field(alias="lessThan", default=None)
    less_than_or_equal: _Text | None = Field(alias="lessThanOrEqual", default=None)
    type: _Text | None = Field(alias="versionType", default=None)
    changes: list[_StatusChange] = []


class _Affected(BaseModel):
    vendor: _Text | None = None
    product: _Text | None = None
    package: _Text | None = Field(alias="packageName", default=None)
    platforms: list[_Text] = []
    # The schema defines a missing default as unknown.
    default_status: str = Field(alias="defaultStatus", default="unknown")
    versions: list[_Version] = []


class _Container(BaseModel):
    provider: _Provider = Field(alias="providerMetadata")
    title: _Text | None = None
    descriptions: list[_LocalText] = []
    rejected_reasons: list[_LocalText] = Field(alias="rejectedReasons", default=[])
    metrics: list[dict[str, Any]] = []
    problem_types: list[_ProblemType] = Field(alias="problemTypes", default=[])
    affected: list[_Affected] = []
    references: list[_Reference] = []


class _Containers(BaseModel):
    cna: _Container
    adp: list[_Container] = []


class _Metadata(BaseModel):
    cve_id: Annotated[str, Field(alias="cveId", pattern=rf"^{_CVE_ID.pattern}$")]
    state: Annotated[str, Field(pattern="^(PUBLISHED|REJECTED)$")]
    published_at: _Time | None = Field(alias="datePublished", default=None)
    reserved_at: _Time | None = Field(alias="dateReserved", default=None)
    updated_at: _Time | None = Field(alias="dateUpdated", default=None)


class _Record(BaseModel):
    metadata: _Metadata = Field(alias="cveMetadata")
    containers: _Containers


def parse_record(content: bytes) -> CveRecord:
    """Read one record. Raises ValueError, with the fields at fault, if it breaks the format."""
    try:
        record = _Record.model_validate_json(content)
    except ValidationError as error:
        fields = sorted({".".join(str(part) for part in item["loc"]) for item in error.errors()})
        raise ValueError(f"invalid fields: {', '.join(fields[:5]) or 'not JSON'}") from error

    metadata, issuer = record.metadata, record.containers.cna
    updated_at = metadata.updated_at or metadata.published_at or metadata.reserved_at
    if updated_at is None:
        raise ValueError("invalid fields: no date at all")
    containers = [
        issuer,
        *(item for item in record.containers.adp if item.provider.name != _COPIED_CONTAINER),
    ]
    return CveRecord(
        cve_id=metadata.cve_id,
        rejected=metadata.state == "REJECTED",
        issuer=issuer.provider.name,
        title=issuer.title,
        description=_in_english(issuer.descriptions or issuer.rejected_reasons),
        published_at=metadata.published_at,
        updated_at=updated_at,
        scores=tuple(score for container in containers for score in _scores(container)),
        # A provider may repeat a weakness. The order is kept.
        weaknesses=tuple(
            dict.fromkeys(
                Weakness(container.provider.name, item.cwe_id)
                for container in containers
                for problem in container.problem_types
                for item in problem.descriptions
                if item.cwe_id
            )
        ),
        affected=tuple(
            {"provider": container.provider.name, **item.model_dump(exclude_defaults=True)}
            | {"default_status": item.default_status}
            for container in containers
            for item in container.affected
        ),
        references=tuple(
            dict.fromkeys(item.url for container in containers for item in container.references)
        ),
    )


def _in_english(texts: list[_LocalText]) -> str:
    english = (item.value for item in texts if item.lang.lower().startswith("en"))
    return next(english, texts[0].value if texts else "")


def _scores(container: _Container) -> Iterator[CvssScore]:
    for metric in container.metrics:
        for key in _CVSS_KEYS:
            if key not in metric:
                continue
            try:
                cvss = _Cvss.model_validate(metric[key])
            except ValidationError:
                continue  # Some issuers give a vector without a score. That is not a score.
            yield CvssScore(container.provider.name, cvss.version, cvss.score, cvss.vector)


class _ChangedRecord(BaseModel):
    cve_id: str = Field(alias="cveId")


class _ChangeEntry(BaseModel):
    fetched_at: AwareDatetime = Field(alias="fetchTime")
    new: list[_ChangedRecord] = []
    updated: list[_ChangedRecord] = []


class _ChangeLog(BaseModel):
    entries: list[_ChangeEntry] = Field(min_length=1)


@dataclass(frozen=True, slots=True)
class Changes:
    cve_ids: frozenset[str]
    newest: datetime


def parse_change_log(content: bytes, since: datetime) -> Changes | None:
    """The records that changed after a moment, or None if the log does not reach back that far."""
    try:
        log = _ChangeLog.model_validate_json(b'{"entries":' + content + b"}")
    except ValidationError as error:
        raise MalformedPayloadError("The payload is not a CVE List change log.") from error
    if min(entry.fetched_at for entry in log.entries) > since:
        return None
    return Changes(
        cve_ids=frozenset(
            item.cve_id
            for entry in log.entries
            if entry.fetched_at > since
            for item in (*entry.new, *entry.updated)
            if _CVE_ID.fullmatch(item.cve_id)
        ),
        newest=max(entry.fetched_at for entry in log.entries),
    )


def read_archive(chunks: Iterable[bytes]) -> Iterator[bytes]:
    """Every record of a daily archive, a zip file within a zip file.

    Reads it as it arrives, because the archive is larger than the disk space of a small host.
    """
    try:
        for _, _, inner in stream_unzip(chunks):
            for name, _, content in stream_unzip(inner):
                # Every file has to be read, wanted or not, to reach the next one.
                record = b"".join(content)
                if _CVE_ID.fullmatch(PurePosixPath(name.decode()).stem):
                    yield record
    except (UnzipError, UnicodeDecodeError) as error:
        raise MalformedPayloadError("The payload is not a CVE List archive.") from error
