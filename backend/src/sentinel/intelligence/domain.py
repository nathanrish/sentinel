"""Vulnerability concepts."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

KEV_SOURCE_ID = "cisa-kev"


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
