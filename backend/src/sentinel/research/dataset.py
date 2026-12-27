"""New CVEs as they were at their cutoff, and what followed."""

import csv
import gzip
import hashlib
import io
from collections import Counter
from collections.abc import Collection, Iterable, Mapping
from dataclasses import asdict, dataclass, fields
from datetime import date
from pathlib import Path

from sentinel.forecasting.listing import Outcome, outcome
from sentinel.ingestion.new_cves import DailyFiles, ListedInKev, read_day
from sentinel.intelligence.new_cves import DAY, NewCve


@dataclass(frozen=True, slots=True, kw_only=True)
class Example(NewCve):
    outcome: Outcome


_COLUMNS = ["cve_id", "published_on", "outcome"]
_COLUMNS += [field.name for field in fields(Example) if field.name not in _COLUMNS]


@dataclass(frozen=True, slots=True)
class Dataset:
    examples: tuple[Example, ...]
    # CVEs and days that were left out, by reason.
    left_out: Mapping[str, int]


def build(
    files: DailyFiles, kev: Collection[ListedInKev], known_until: date, first: date, last: date
) -> Dataset:
    listed_on = {entry.cve_id: entry.date_added for entry in kev}
    left_out: Counter[str] = Counter()
    examples: list[Example] = []
    for number in range((last - first).days + 1):
        day = read_day(files, kev, first + number * DAY)
        if day is None:
            left_out["days without a file"] += 1
            continue
        left_out.update(day.left_out)
        examples += [
            Example(**asdict(cve), outcome=outcome(cve.published_on, listed_on.get(cve.cve_id), known_until))
            for cve in day.cves
        ]
    return Dataset(tuple(examples), dict(left_out))


def write(examples: Iterable[Example], path: Path) -> str:
    """Store the examples as compressed CSV and return the SHA-256 of the text."""
    text = io.StringIO()
    writer = csv.DictWriter(text, _COLUMNS, lineterminator="\n")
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
