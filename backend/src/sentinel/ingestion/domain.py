"""What a source adapter produces, and the ways collection can fail."""

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, ClassVar


class CollectionError(Exception):
    """A collection failed for a known reason. The message is safe to show to users."""

    code: ClassVar[str] = "collection_failed"


class FetchError(CollectionError):
    code = "fetch_failed"

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class NotFoundError(FetchError):
    code = "not_found"


class StorageLimitError(CollectionError):
    code = "storage_limit"


class MalformedPayloadError(CollectionError):
    code = "malformed_payload"


class PartialPayloadError(CollectionError):
    code = "partial_payload"


class OutdatedPayloadError(CollectionError):
    code = "outdated_payload"


class SuspiciousChangeError(CollectionError):
    code = "suspicious_change"


@dataclass(frozen=True, slots=True)
class SourceRecord[T]:
    """One entry of a payload: the source's own fields and SENTINEL's reading of them."""

    record_id: str
    payload: Mapping[str, Any]
    value: T

    @property
    def content_sha256(self) -> str:
        canonical = json.dumps(self.payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(canonical.encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class RejectedRecord:
    record_id: str | None
    reason: str


@dataclass(frozen=True, slots=True)
class ParsedPayload[T]:
    version: str
    # None if the payload does not say.
    released_at: datetime | None
    records: tuple[SourceRecord[T], ...]
    rejected: tuple[RejectedRecord, ...]


@dataclass(frozen=True, slots=True)
class ChangeCounts:
    added: int = 0
    changed: int = 0
    removed: int = 0
