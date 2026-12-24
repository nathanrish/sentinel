"""Vulnerability concepts."""

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from typing import Any

KEV_SOURCE_ID = "cisa-kev"
CVE_LIST_SOURCE_ID = "cve-list"


class KevEventType(StrEnum):
    LISTED = "kev_listed"
    AMENDED = "kev_amended"
    REMOVED = "kev_removed"


@dataclass(frozen=True, slots=True)
class KevEntry:
    """One entry of CISA's Known Exploited Vulnerabilities catalogue."""

    cve_id: str
    vendor: str
    product: str
    name: str
    description: str
    required_action: str
    date_added: date
    due_date: date | None
    # True when CISA knows of ransomware use. None when it does not know. CISA never states "no".
    known_ransomware_use: bool | None
    cwes: tuple[str, ...]
    notes: str


class Severity(StrEnum):
    NONE = "none"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass(frozen=True, slots=True)
class CvssScore:
    provider: str
    version: str
    score: float
    vector: str

    @property
    def severity(self) -> Severity:
        """The rating that the CVSS specification gives this score. Version 2 has no critical or none."""
        if self.version == "2.0":
            bands = [(7.0, Severity.HIGH), (4.0, Severity.MEDIUM), (0.0, Severity.LOW)]
        else:
            bands = [
                (9.0, Severity.CRITICAL),
                (7.0, Severity.HIGH),
                (4.0, Severity.MEDIUM),
                (0.1, Severity.LOW),
            ]
        return next((severity for floor, severity in bands if self.score >= floor), Severity.NONE)


@dataclass(frozen=True, slots=True)
class Weakness:
    provider: str
    cwe_id: str


@dataclass(frozen=True, slots=True)
class CveRecord:
    """One record of the CVE List. Everything that a provider added carries that provider's name."""

    cve_id: str
    rejected: bool
    issuer: str
    title: str | None
    description: str
    published_at: datetime | None
    updated_at: datetime
    scores: tuple[CvssScore, ...]
    weaknesses: tuple[Weakness, ...]
    # As each provider states it: provider, vendor, product, default status and versions.
    affected: tuple[dict[str, Any], ...]
    references: tuple[str, ...]

    @property
    def main_score(self) -> CvssScore | None:
        """The issuer's score if it gave one, and among those the newest CVSS version."""
        return max(self.scores, key=lambda item: (item.provider == self.issuer, item.version), default=None)
