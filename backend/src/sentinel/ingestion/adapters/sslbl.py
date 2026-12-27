"""Reads the SSL Blacklist of abuse.ch: fingerprints of the TLS certificates of malware servers.

Format: https://sslbl.abuse.ch/blacklist/
"""

import csv
import re
from datetime import UTC, datetime

from sentinel.ingestion.domain import (
    MalformedPayloadError,
    ParsedPayload,
    PartialPayloadError,
    RejectedRecord,
    SourceRecord,
)
from sentinel.intelligence.domain import CertificateListing

SOURCE_ID = "abusech-sslbl"
SOURCE_NAME = "SSL Blacklist, abuse.ch"
HOMEPAGE_URL = "https://sslbl.abuse.ch/"
LICENCE = "CC0-1.0"

_FIELDS = ("Listingdate", "SHA1", "Listingreason")
_UPDATED = re.compile(r"^# Last updated: (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) UTC", re.MULTILINE)
_COLUMNS = re.compile(rf"^# {','.join(_FIELDS)}\s*$", re.MULTILINE)
_END = re.compile(r"^# END \((\d+)\) entries\s*\Z", re.MULTILINE)
_SHA1 = re.compile(r"[0-9a-f]{40}")
_FAMILY = re.compile(r"(.+?) (?:C&C|malware distribution|MITM)")
# What the source writes when it does not know the family.
_NO_FAMILY = "malware"


def parse_certificates(content: bytes) -> ParsedPayload[CertificateListing]:
    try:
        text = content.decode()
    except UnicodeDecodeError as error:
        raise MalformedPayloadError("The payload is not text.") from error
    updated = _UPDATED.search(text)
    if updated is None or _COLUMNS.search(text) is None:
        raise MalformedPayloadError("The payload is not the SSL Blacklist.")
    end = _END.search(text)
    if end is None:
        raise PartialPayloadError("The end of the list is missing.")

    records: dict[str, SourceRecord[CertificateListing]] = {}
    rejected: list[RejectedRecord] = []
    rows = [row for row in csv.reader(line for line in text.splitlines() if not line.startswith("#")) if row]
    if len(rows) != int(end[1]) or not rows:
        raise PartialPayloadError(f"The list has {len(rows)} entries and says that it has {end[1]}.")
    for row in rows:
        try:
            listing = _listing(row)
        except ValueError as error:
            rejected.append(RejectedRecord(row[1] if len(row) > 1 else None, str(error)))
            continue
        if listing.sha1 in records:
            rejected.append(RejectedRecord(listing.sha1, "repeated in the list"))
            continue
        payload = dict(zip(_FIELDS, row, strict=True))
        records[listing.sha1] = SourceRecord(listing.sha1, payload, listing)
    return ParsedPayload(updated[1], _moment(updated[1]), tuple(records.values()), tuple(rejected))


def _listing(row: list[str]) -> CertificateListing:
    if len(row) != len(_FIELDS):
        raise ValueError(f"{len(row)} fields instead of {len(_FIELDS)}")
    listed_at, sha1, reason = (field.strip() for field in row)
    sha1 = sha1.lower()
    if not _SHA1.fullmatch(sha1):
        raise ValueError("not a SHA-1 fingerprint")
    if not reason:
        raise ValueError("no reason")
    family = _FAMILY.fullmatch(reason)
    named = family is not None and family[1].casefold() != _NO_FAMILY
    return CertificateListing(sha1, _moment(listed_at), reason, family[1] if family and named else None)


def _moment(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)
