"""A CVE as it was known at the end of the day after its publication. Nothing here reads the database."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

DAY = timedelta(days=1)


@dataclass(frozen=True, slots=True, kw_only=True)
class NewCve:
    cve_id: str
    published_on: date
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


def cutoff(published_on: date) -> datetime:
    """The end of the day after publication. Nothing newer may be used."""
    return datetime.combine(published_on + 2 * DAY, time(), UTC)
