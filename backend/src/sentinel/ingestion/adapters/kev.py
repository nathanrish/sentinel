"""Reads CISA's Known Exploited Vulnerabilities catalogue.

Format: https://github.com/cisagov/kev-data
"""

import gzip
from datetime import date, datetime
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints, ValidationError

from sentinel.ingestion.domain import (
    MalformedPayloadError,
    ParsedPayload,
    PartialPayloadError,
    RejectedRecord,
    SourceRecord,
)
from sentinel.intelligence.domain import KEV_SOURCE_ID, KevEntry

SOURCE_ID = KEV_SOURCE_ID
SOURCE_NAME = "CISA Known Exploited Vulnerabilities"
HOMEPAGE_URL = "https://www.cisa.gov/known-exploited-vulnerabilities-catalog"
LICENCE = "CC0-1.0"

_Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
_GZIP_MARK = b"\x1f\x8b"


class _Catalogue(BaseModel):
    version: _Text = Field(alias="catalogVersion")
    released_at: AwareDatetime = Field(alias="dateReleased")
    count: int
    vulnerabilities: list[dict[str, Any]]


class _Entry(BaseModel):
    cve_id: Annotated[str, StringConstraints(pattern=r"^CVE-\d{4}-\d{4,}$")] = Field(alias="cveID")
    vendor: _Text = Field(alias="vendorProject")
    product: _Text
    name: _Text = Field(alias="vulnerabilityName")
    description: _Text = Field(alias="shortDescription")
    required_action: _Text = Field(alias="requiredAction")
    date_added: date = Field(alias="dateAdded")
    due_date: date | None = Field(alias="dueDate", default=None)
    ransomware: Literal["Known", "Unknown"] = Field(alias="knownRansomwareCampaignUse", default="Unknown")
    cwes: tuple[str, ...] = ()
    notes: str = ""

    def to_domain(self) -> KevEntry:
        return KevEntry(
            cve_id=self.cve_id,
            vendor=self.vendor,
            product=self.product,
            name=self.name,
            description=self.description,
            required_action=self.required_action,
            date_added=self.date_added,
            due_date=self.due_date,
            known_ransomware_use=True if self.ransomware == "Known" else None,
            cwes=self.cwes,
            notes=self.notes,
        )


def parse_kev(content: bytes) -> ParsedPayload[KevEntry]:
    try:
        catalogue = _Catalogue.model_validate_json(content)
    except ValidationError as error:
        raise MalformedPayloadError("The payload is not a KEV catalogue.") from error
    if catalogue.count != len(catalogue.vulnerabilities):
        raise PartialPayloadError(
            f"The catalogue declares {catalogue.count} entries but holds {len(catalogue.vulnerabilities)}."
        )

    records: dict[str, SourceRecord[KevEntry]] = {}
    rejected: list[RejectedRecord] = []
    for payload in catalogue.vulnerabilities:
        record_id = str(payload["cveID"]) if "cveID" in payload else None
        try:
            entry = _Entry.model_validate(payload).to_domain()
        except ValidationError as error:
            fields = ", ".join(sorted({str(item["loc"][0]) for item in error.errors()}))
            rejected.append(RejectedRecord(record_id, f"invalid fields: {fields}"))
            continue
        if entry.cve_id in records:
            rejected.append(RejectedRecord(record_id, "repeated in the catalogue"))
            continue
        records[entry.cve_id] = SourceRecord(entry.cve_id, payload, entry)

    released_at: datetime = catalogue.released_at
    return ParsedPayload(catalogue.version, released_at, tuple(records.values()), tuple(rejected))


def read_catalogue_file(path: Path) -> tuple[ParsedPayload[KevEntry], date]:
    """A catalogue on disk, which may be compressed with gzip, and the day of its release."""
    content = path.read_bytes()
    payload = parse_kev(gzip.decompress(content) if content.startswith(_GZIP_MARK) else content)
    if payload.released_at is None:
        raise ValueError("the catalogue has no release date")
    return payload, payload.released_at.date()
