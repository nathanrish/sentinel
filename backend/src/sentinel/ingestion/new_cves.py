"""Reads new CVEs as they were at their cutoff, from the daily files of the CVE List and EPSS.

Training and the application both use it, so that a model sees in both what it learned from (ADR-033).
"""

import io
import json
import zipfile
from collections import Counter
from collections.abc import Callable, Collection, Iterator, Mapping
from dataclasses import dataclass
from datetime import date, datetime, time
from http import HTTPStatus
from pathlib import PurePosixPath
from typing import Any, Protocol

from sentinel.ingestion.adapters import cve_list, epss
from sentinel.ingestion.adapters.epss import ScoreFile
from sentinel.ingestion.domain import FetchError, MalformedPayloadError
from sentinel.intelligence.domain import CveRecord, main_score
from sentinel.intelligence.naming import names_nothing, vendor_key
from sentinel.intelligence.new_cves import DAY, NewCve, cutoff

_CISA_ASSESSMENT = "ssvc"
_COPIED_CONTAINER = "CVE"
# EPSS answers with "forbidden" for a day that it does not have.
MISSING = {HTTPStatus.NOT_FOUND, HTTPStatus.FORBIDDEN}


class LeakageError(Exception):
    """An input was not available yet when the forecast would have been made."""


class DailyFiles(Protocol):
    """Each method returns None if the source has no file of the day."""

    def records(self, day: date) -> dict[str, bytes] | None: ...
    def scores(self, day: date) -> ScoreFile | None: ...


class RemoteFiles:
    """The daily files, read from their sources."""

    def __init__(self, fetch: Callable[[str], bytes]) -> None:
        self._fetch = fetch

    def records(self, day: date) -> dict[str, bytes] | None:
        content = self._get(cve_list.changes_url(day))
        return None if content is None else read_changes(content)

    def scores(self, day: date) -> ScoreFile | None:
        content = self._get(epss.file_url(day))
        return None if content is None else epss.parse_file(content)

    def _get(self, url: str) -> bytes | None:
        try:
            return self._fetch(url)
        except FetchError as error:
            if error.status in MISSING:
                return None
            raise


def read_changes(content: bytes) -> dict[str, bytes]:
    """The records of a daily archive of changes, by CVE ID."""
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            return {
                cve_id: archive.read(name)
                for name in archive.namelist()
                if cve_list.is_cve_id(cve_id := PurePosixPath(name).stem)
            }
    except zipfile.BadZipFile as error:
        raise MalformedPayloadError("The payload is not a daily archive of changed CVE records.") from error


@dataclass(frozen=True, slots=True)
class ListedInKev:
    cve_id: str
    vendor: str
    date_added: date


@dataclass(frozen=True, slots=True)
class PublicationDay:
    cves: tuple[NewCve, ...]
    # How many CVEs of the day are not among them, by reason.
    left_out: Mapping[str, int]


def read_day(files: DailyFiles, kev: Collection[ListedInKev], published_on: date) -> PublicationDay | None:
    """The CVEs published on a day that were not in KEV by the cutoff, or None if a file is missing."""
    next_day = published_on + DAY
    on_the_day, day_after = files.records(published_on), files.records(next_day)
    scores = files.scores(next_day)
    if on_the_day is None or day_after is None or scores is None:
        # Later data would show what happened since, so the day is not filled in.
        return None
    # A file can be read when its day has ended.
    if datetime.combine(scores.day + DAY, time(), cutoff(published_on).tzinfo) > cutoff(published_on):
        raise LeakageError(f"The EPSS file of {scores.day} is too new for CVEs published on {published_on}.")

    known = [entry for entry in kev if entry.date_added <= next_day]
    listed = {entry.cve_id for entry in known}
    vendors = Counter(vendor_key(entry.vendor) for entry in known)
    left_out: Counter[str] = Counter()
    cves = []
    for cve_id in on_the_day | day_after:
        # The version of the day after comes first.
        versions = [day[cve_id] for day in (day_after, on_the_day) if cve_id in day]
        published = [
            (version, document) for version in versions if (document := _published(version, published_on))
        ]
        if not published:
            continue
        # Some archives were made a few minutes after midnight and hold changes from after the cutoff.
        in_time = [
            (record, document)
            for version, document in published
            if (record := _parse(version)) and record.updated_at <= cutoff(published_on)
        ]
        if not in_time:
            left_out["no readable version from before the cutoff"] += 1
        elif in_time[0][0].rejected:
            left_out["rejected by the cutoff"] += 1
        elif cve_id in listed:
            left_out["in KEV by the cutoff"] += 1
        else:
            cves.append(_new_cve(*in_time[0], published_on, scores, vendors))
    return PublicationDay(tuple(sorted(cves, key=lambda cve: cve.cve_id)), dict(left_out))


def _published(content: bytes, day: date) -> dict[str, Any] | None:
    """The record, if it was published on this day."""
    text = day.isoformat()
    # Reading only what can match saves most of the time.
    if text.encode() not in content:
        return None
    document: dict[str, Any] = json.loads(content)
    published_at = str(document["cveMetadata"].get("datePublished", ""))
    return document if published_at.startswith(text) else None


def _parse(content: bytes) -> CveRecord | None:
    try:
        return cve_list.parse_record(content)
    except ValueError:
        return None


def _new_cve(
    record: CveRecord,
    document: dict[str, Any],
    published_on: date,
    scores: ScoreFile,
    vendors: Mapping[str, int],
) -> NewCve:
    cvss = main_score(record.issuer, record.scores, None)
    epss_score = scores.scores.get(record.cve_id)
    named = {str(item["vendor"]) for item in record.affected if item.get("vendor")}
    keys = {vendor_key(name) for name in named if not names_nothing(name)}
    return NewCve(
        cve_id=record.cve_id,
        published_on=published_on,
        epss=epss_score[0] if epss_score else None,
        epss_model=scores.model_version,
        issuer=record.issuer,
        cvss_version=cvss.version if cvss else "",
        cvss_vector=cvss.vector if cvss else "",
        cvss_score=cvss.score if cvss else None,
        cwe_id=record.weaknesses[0].cwe_id if record.weaknesses else "",
        references=len(record.references),
        reference_tags=" ".join(sorted(_reference_tags(document))),
        vendor_kev_entries=sum(vendors[key] for key in keys),
        exploitation=_exploitation(document),
    )


def _containers(document: dict[str, Any]) -> list[dict[str, Any]]:
    containers = document["containers"]
    return [containers["cna"], *containers.get("adp", [])]


def _reference_tags(document: dict[str, Any]) -> set[str]:
    return {
        tag
        for container in _containers(document)
        if container.get("providerMetadata", {}).get("shortName") != _COPIED_CONTAINER
        for reference in container.get("references", [])
        for tag in reference.get("tags", [])
        # The others name the format of an older list.
        if not tag.startswith(("x_", "X_"))
    }


def _exploitation(document: dict[str, Any]) -> str:
    return next(_assessments(document), "")


def _assessments(document: dict[str, Any]) -> Iterator[str]:
    for container in _containers(document):
        for metric in container.get("metrics", []):
            other = metric.get("other", {})
            if other.get("type") == _CISA_ASSESSMENT:
                for option in other["content"].get("options", []):
                    if "Exploitation" in option:
                        yield str(option["Exploitation"]).lower()
