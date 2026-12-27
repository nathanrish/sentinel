"""What was known about each new CVE at the end of the day after it was published, and what followed."""

import csv
import gzip
import hashlib
import io
import json
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import asdict, dataclass, fields
from datetime import date, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, Protocol

from sentinel.forecasting.domain import start_of
from sentinel.ingestion.adapters import cve_list
from sentinel.ingestion.adapters.epss import ScoreFile
from sentinel.intelligence.domain import CveRecord, KevEntry, main_score
from sentinel.intelligence.naming import names_nothing, vendor_key
from sentinel.research.archives import DAY

# Counted from the day of publication, which is day 0.
HORIZON_DAYS = 30
_CISA_ASSESSMENT = "ssvc"
_COPIED_CONTAINER = "CVE"


class LeakageError(Exception):
    """An input was not available yet when the forecast would have been made."""


class Outcome(StrEnum):
    LISTED = "listed"
    NOT_LISTED = "not listed"
    PENDING = "pending"


@dataclass(frozen=True, slots=True)
class Example:
    cve_id: str
    published_on: date
    outcome: Outcome
    epss: float | None
    epss_model: str
    issuer: str
    cvss_version: str
    cvss_vector: str
    cvss_score: float | None
    cwe_id: str
    references: int
    # Sorted, with spaces between them.
    reference_tags: str
    vendor_kev_entries: int
    # What CISA's assessment (SSVC) says about exploitation, or nothing if there is none yet.
    exploitation: str


@dataclass(frozen=True, slots=True)
class Dataset:
    examples: tuple[Example, ...]
    # CVEs and days that were left out, by reason.
    left_out: Mapping[str, int]


class DailyFiles(Protocol):
    def records(self, day: date) -> dict[str, bytes] | None: ...
    def scores(self, day: date) -> ScoreFile | None: ...
    def available_from(self, day: date) -> datetime: ...


def cutoff(published_on: date) -> datetime:
    """The moment of the forecast: the end of the day after publication."""
    return start_of(published_on + 2 * DAY)


def outcome_known_on(published_on: date) -> date:
    """The first day on which the outcome is certain."""
    return published_on + (HORIZON_DAYS + 1) * DAY


def outcome(published_on: date, listed_on: date | None, catalogue_date: date) -> Outcome | None:
    """What followed, or None for a CVE that KEV already held at the cutoff."""
    if listed_on is not None and listed_on < cutoff(published_on).date():
        return None
    if listed_on is not None and listed_on < outcome_known_on(published_on):
        return Outcome.LISTED
    return Outcome.NOT_LISTED if catalogue_date >= outcome_known_on(published_on) else Outcome.PENDING


def build(
    files: DailyFiles, kev: Iterable[KevEntry], catalogue_date: date, first: date, last: date
) -> Dataset:
    entries = tuple(kev)
    left_out: Counter[str] = Counter()
    examples: list[Example] = []
    for number in range((last - first).days + 1):
        examples += _examples_of(files, entries, catalogue_date, first + number * DAY, left_out)
    return Dataset(tuple(sorted(examples, key=lambda item: (item.published_on, item.cve_id))), dict(left_out))


def _examples_of(
    files: DailyFiles,
    kev: tuple[KevEntry, ...],
    catalogue_date: date,
    published_on: date,
    left_out: Counter[str],
) -> Iterator[Example]:
    next_day = published_on + DAY
    on_the_day, day_after, scores = (
        files.records(published_on),
        files.records(next_day),
        files.scores(next_day),
    )
    if on_the_day is None or day_after is None or scores is None:
        # Later data would show what happened since, so the day is not filled in.
        left_out["days without a file"] += 1
        return
    _require_available(files.available_from(next_day), published_on, "files of the day")
    _require_available(start_of(scores.day + DAY), published_on, "EPSS file")

    listed_on = {entry.cve_id: entry.date_added for entry in kev}
    vendors = Counter(vendor_key(entry.vendor) for entry in kev if entry.date_added <= next_day)
    for cve_id in on_the_day | day_after:
        # The version of the day after comes first.
        versions = [day[cve_id] for day in (day_after, on_the_day) if cve_id in day]
        # Reading only what can match saves most of the time.
        if not any(published_on.isoformat().encode() in version for version in versions):
            continue
        documents = [json.loads(version) for version in versions]
        if not any(_published(document, published_on) for document in documents):
            continue
        # Some archives were made a few minutes after midnight and hold changes from after the cutoff.
        in_time = [
            (record, document)
            for version, document in zip(versions, documents, strict=True)
            if _published(document, published_on)
            and (record := _parse(version)) is not None
            and record.updated_at <= cutoff(published_on)
        ]
        if not in_time:
            left_out["no readable version from before the cutoff"] += 1
            continue
        record, document = in_time[0]
        followed = outcome(published_on, listed_on.get(cve_id), catalogue_date)
        if record.rejected:
            left_out["rejected by the cutoff"] += 1
        elif followed is None:
            left_out["in KEV by the cutoff"] += 1
        else:
            yield _example(
                record, document, published_on=published_on, followed=followed, scores=scores, vendors=vendors
            )


def _parse(content: bytes) -> CveRecord | None:
    try:
        return cve_list.parse_record(content)
    except ValueError:
        return None


def _published(document: dict[str, Any], day: date) -> bool:
    return str(document["cveMetadata"].get("datePublished", "")).startswith(day.isoformat())


def _require_available(available_at: datetime, published_on: date, what: str) -> None:
    if available_at > cutoff(published_on):
        raise LeakageError(
            f"{what}: from {available_at}, after the cutoff for CVEs published on {published_on}"
        )


def _example(
    record: CveRecord,
    document: dict[str, Any],
    *,
    published_on: date,
    followed: Outcome,
    scores: ScoreFile,
    vendors: Mapping[str, int],
) -> Example:
    score = scores.scores.get(record.cve_id)
    cvss = main_score(record.issuer, record.scores, None)
    named = {str(item["vendor"]) for item in record.affected if item.get("vendor")}
    keys = {vendor_key(name) for name in named if not names_nothing(name)}
    return Example(
        cve_id=record.cve_id,
        published_on=published_on,
        outcome=followed,
        epss=score[0] if score else None,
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
    for container in _containers(document):
        for metric in container.get("metrics", []):
            other = metric.get("other", {})
            if other.get("type") != _CISA_ASSESSMENT:
                continue
            for option in other["content"].get("options", []):
                if "Exploitation" in option:
                    return str(option["Exploitation"]).lower()
    return ""


def write(examples: Iterable[Example], path: Path) -> str:
    """Store the examples as compressed CSV and return the SHA-256 of the text."""
    text = io.StringIO()
    writer = csv.DictWriter(text, [field.name for field in fields(Example)], lineterminator="\n")
    writer.writeheader()
    writer.writerows(asdict(example) for example in examples)
    content = text.getvalue().encode()
    path.write_bytes(gzip.compress(content, mtime=0))
    return hashlib.sha256(content).hexdigest()


def read(path: Path) -> tuple[tuple[Example, ...], str]:
    """The examples of a stored dataset, and the SHA-256 of its text."""
    content = gzip.decompress(path.read_bytes())
    rows = csv.DictReader(io.StringIO(content.decode()))
    return tuple(_from_row(row) for row in rows), hashlib.sha256(content).hexdigest()


def _from_row(row: dict[str, str]) -> Example:
    return Example(
        cve_id=row["cve_id"],
        published_on=date.fromisoformat(row["published_on"]),
        outcome=Outcome(row["outcome"]),
        epss=_number(row["epss"]),
        epss_model=row["epss_model"],
        issuer=row["issuer"],
        cvss_version=row["cvss_version"],
        cvss_vector=row["cvss_vector"],
        cvss_score=_number(row["cvss_score"]),
        cwe_id=row["cwe_id"],
        references=int(row["references"]),
        reference_tags=row["reference_tags"],
        vendor_kev_entries=int(row["vendor_kev_entries"]),
        exploitation=row["exploitation"],
    )


def _number(text: str) -> float | None:
    return float(text) if text else None
