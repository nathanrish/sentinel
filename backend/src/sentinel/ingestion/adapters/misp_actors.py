"""Reads the threat actors of the MISP galaxy, a list that a community maintains by hand.

Format: https://github.com/MISP/misp-galaxy
"""

from typing import Annotated, Any
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints, ValidationError

from sentinel.ingestion.domain import MalformedPayloadError, ParsedPayload, RejectedRecord, SourceRecord
from sentinel.intelligence.domain import ACTORS_SOURCE_ID, ActorRecord

SOURCE_ID = ACTORS_SOURCE_ID
SOURCE_NAME = "MISP galaxy, threat actors"
HOMEPAGE_URL = "https://www.misp-galaxy.org/threat-actor/"
LICENCE = "CC0-1.0"

type _Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
type _Url = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^https?://")]


class _File(BaseModel):
    type: str = Field(pattern="^threat-actor$")
    version: int
    values: list[dict[str, Any]] = Field(min_length=1)


class _Meta(BaseModel):
    synonyms: tuple[_Name, ...] = ()
    refs: tuple[_Url, ...] = Field(min_length=1)


class _Actor(BaseModel):
    uuid: UUID
    value: _Name
    meta: _Meta


def parse_actors(content: bytes) -> ParsedPayload[ActorRecord]:
    try:
        file = _File.model_validate_json(content)
    except ValidationError as error:
        raise MalformedPayloadError("The payload is not MISP's list of threat actors.") from error

    records: dict[str, SourceRecord[ActorRecord]] = {}
    rejected: list[RejectedRecord] = []
    for payload in file.values:
        record_id = str(payload.get("uuid"))
        try:
            actor = _Actor.model_validate(payload)
        except ValidationError as error:
            fields = sorted({".".join(str(part) for part in item["loc"][:2]) for item in error.errors()})
            rejected.append(RejectedRecord(record_id, f"invalid fields: {', '.join(fields)}"))
            continue
        if record_id in records:
            rejected.append(RejectedRecord(record_id, "repeated in the file"))
            continue
        names = dict.fromkeys(name for name in actor.meta.synonyms if name != actor.value)
        value = ActorRecord(actor.value, tuple(names), tuple(dict.fromkeys(actor.meta.refs)))
        records[record_id] = SourceRecord(record_id, payload, value)
    # The file has a number, but no date.
    return ParsedPayload(f"Version {file.version}", None, tuple(records.values()), tuple(rejected))
