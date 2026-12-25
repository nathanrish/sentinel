"""Reads the mappings of KEV entries to ATT&CK techniques by MITRE's Center for Threat-Informed Defense.

Format: https://github.com/center-for-threat-informed-defense/mappings-explorer
"""

import re
from datetime import UTC, datetime
from typing import Annotated, Any

from pydantic import BaseModel, Field, StringConstraints, ValidationError, field_validator

from sentinel.ingestion.domain import MalformedPayloadError, ParsedPayload, RejectedRecord, SourceRecord
from sentinel.intelligence.domain import MAPPINGS_SOURCE_ID, TechniqueClaim, TechniqueClaimType

SOURCE_ID = MAPPINGS_SOURCE_ID
SOURCE_NAME = "Mappings Explorer, Center for Threat-Informed Defense"
HOMEPAGE_URL = "https://ctid.mitre.org/mappings/"
LICENCE = "Apache-2.0"

_URL = re.compile(r"https?://\S+")


class _Metadata(BaseModel):
    framework: str = Field(alias="mapping_framework", pattern="^kev$")
    framework_version: str = Field(alias="mapping_framework_version")
    attack_version: str = Field(pattern=r"^\d{1,3}\.\d{1,3}$")
    last_update: datetime

    @field_validator("last_update", mode="before")
    @classmethod
    def _read_american_date(cls, value: object) -> datetime:
        return datetime.strptime(str(value), "%m/%d/%Y").replace(tzinfo=UTC)


class _File(BaseModel):
    metadata: _Metadata
    mapping_objects: list[dict[str, Any]] = Field(min_length=1)


class _Mapping(BaseModel):
    cve_id: Annotated[str, StringConstraints(pattern=r"^CVE-\d{4}-\d{4,}$")] = Field(alias="capability_id")
    technique_id: Annotated[str, StringConstraints(pattern=r"^T\d{4}(\.\d{3})?$")] = Field(
        alias="attack_object_id"
    )
    type: TechniqueClaimType = Field(alias="mapping_type")
    comment: Annotated[str, StringConstraints(strip_whitespace=True)] = Field(alias="comments", default="")
    references: tuple[str, ...]

    @field_validator("references")
    @classmethod
    def _find_addresses(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        """Some entries hold several addresses, and some hold parts of a sentence."""
        found = [url.rstrip(";,") for entry in value for url in _URL.findall(entry)]
        if not found:
            raise ValueError("no address of a report")
        return tuple(dict.fromkeys(found))


def parse_mappings(content: bytes) -> ParsedPayload[TechniqueClaim]:
    try:
        file = _File.model_validate_json(content)
    except ValidationError as error:
        raise MalformedPayloadError("The payload is not a file of mappings from KEV to ATT&CK.") from error

    records: dict[str, SourceRecord[TechniqueClaim]] = {}
    rejected: list[RejectedRecord] = []
    for payload in file.mapping_objects:
        parts = (payload.get(name) for name in ("capability_id", "mapping_type", "attack_object_id"))
        record_id = " ".join(str(part) for part in parts)
        try:
            mapping = _Mapping.model_validate(payload)
        except ValidationError as error:
            fields = ", ".join(sorted({str(item["loc"][0]) for item in error.errors()}))
            rejected.append(RejectedRecord(record_id, f"invalid fields: {fields}"))
            continue
        if record_id in records:
            rejected.append(RejectedRecord(record_id, "repeated in the file"))
            continue
        claim = TechniqueClaim(
            cve_id=mapping.cve_id,
            technique_id=mapping.technique_id,
            type=mapping.type,
            comment=mapping.comment,
            report_urls=mapping.references,
            attack_version=file.metadata.attack_version,
        )
        records[record_id] = SourceRecord(record_id, payload, claim)
    version = f"KEV of {file.metadata.framework_version}, ATT&CK {file.metadata.attack_version}"
    return ParsedPayload(version, file.metadata.last_update, tuple(records.values()), tuple(rejected))
