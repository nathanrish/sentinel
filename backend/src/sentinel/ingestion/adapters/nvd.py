"""Reads the API of the National Vulnerability Database (NVD), version 2.0.

Format and limits: https://nvd.nist.gov/developers/start-here
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

from pydantic import BaseModel, Field, ValidationError

from sentinel.ingestion.domain import MalformedPayloadError, RejectedRecord
from sentinel.intelligence.domain import NVD_SOURCE_ID, CvssScore, NvdAnalysis

SOURCE_ID = NVD_SOURCE_ID
SOURCE_NAME = "National Vulnerability Database (NVD), NIST"
HOMEPAGE_URL = "https://nvd.nist.gov"
# NVD asks applications to display the second sentence.
LICENCE = (
    "Public domain. This product uses data from the NVD API but is not endorsed or certified by the NVD."
)

_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0/"
PAGE_SIZE = 2000
# NVD allows 5 requests in 30 seconds without a key, and asks for a pause of six seconds.
SECONDS_BETWEEN_REQUESTS = 6.5
# NVD asks for no more than one automated update every two hours.
SHORTEST_INTERVAL = timedelta(hours=2)
# NVD refuses more than 120 days.
LONGEST_RANGE = timedelta(days=120)

_OWN = "nvd@nist.gov"
_CWE_ID = re.compile(r"CWE-\d+")


def page_url(start: int, changed: tuple[datetime, datetime] | None = None) -> str:
    """The address of a page of all records, or of those that NVD changed within a range."""
    parameters: dict[str, str | int] = {"resultsPerPage": PAGE_SIZE, "startIndex": start}
    if changed:
        first, last = (moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.000Z") for moment in changed)
        parameters |= {"lastModStartDate": first, "lastModEndDate": last}
    return f"{_URL}?{urlencode(parameters)}"


@dataclass(frozen=True, slots=True)
class Page:
    total: int
    # How many records the page held, valid or not.
    size: int
    analyses: tuple[NvdAnalysis, ...]
    rejected: tuple[RejectedRecord, ...]


class _Payload(BaseModel):
    format: str = Field(pattern="^NVD_CVE$")
    total: int = Field(alias="totalResults", ge=0)
    items: list[dict[str, object]] = Field(alias="vulnerabilities")


class _Cvss(BaseModel):
    version: str
    score: float = Field(alias="baseScore", ge=0, le=10)
    vector: str = Field(alias="vectorString")


class _Metric(BaseModel):
    source: str
    cvss: _Cvss = Field(alias="cvssData")


class _Metrics(BaseModel):
    v40: list[_Metric] = Field(default=[], alias="cvssMetricV40")
    v31: list[_Metric] = Field(default=[], alias="cvssMetricV31")
    v30: list[_Metric] = Field(default=[], alias="cvssMetricV30")
    v2: list[_Metric] = Field(default=[], alias="cvssMetricV2")


class _Text(BaseModel):
    value: str


class _Weakness(BaseModel):
    source: str
    description: list[_Text]


class _Cve(BaseModel):
    id: str = Field(pattern=r"^CVE-\d{4}-\d{4,}$")
    status: str = Field(alias="vulnStatus", min_length=1)
    updated_at: datetime = Field(alias="lastModified")
    metrics: _Metrics = _Metrics()
    weaknesses: list[_Weakness] = []


class _Item(BaseModel):
    cve: _Cve


def parse_page(content: bytes) -> Page:
    try:
        payload = _Payload.model_validate_json(content)
    except ValidationError as error:
        raise MalformedPayloadError("The payload is not a page of NVD records.") from error
    analyses, rejected = [], []
    for item in payload.items:
        try:
            analyses.append(_analysis(_Item.model_validate(item).cve))
        except ValidationError as error:
            cve = item.get("cve")
            record_id = str(cve.get("id")) if isinstance(cve, dict) else None
            first = error.errors()[0]
            place = ".".join(str(part) for part in first["loc"])
            rejected.append(RejectedRecord(record_id, f"{place}: {first['msg']}"))
    return Page(payload.total, len(payload.items), tuple(analyses), tuple(rejected))


def _analysis(cve: _Cve) -> NvdAnalysis:
    """What NVD itself adds. Its records also repeat other providers, whom the CVE List already covers."""
    # NVD gives times in UTC, without saying so in the value.
    updated_at = cve.updated_at if cve.updated_at.tzinfo else cve.updated_at.replace(tzinfo=UTC)
    return NvdAnalysis(
        cve_id=cve.id,
        status=cve.status,
        updated_at=updated_at,
        scores=tuple(_scores(cve.metrics)),
        # NVD also uses values such as "NVD-CWE-noinfo", which name no weakness.
        cwe_ids=tuple(
            sorted(
                {
                    text.value
                    for weakness in cve.weaknesses
                    if weakness.source == _OWN
                    for text in weakness.description
                    if _CWE_ID.fullmatch(text.value)
                }
            )
        ),
    )


def _scores(metrics: _Metrics) -> Iterator[CvssScore]:
    for metric in (*metrics.v40, *metrics.v31, *metrics.v30, *metrics.v2):
        if metric.source == _OWN:
            yield CvssScore("NVD", metric.cvss.version, metric.cvss.score, metric.cvss.vector)
