"""Vulnerability concepts."""

from bisect import bisect_right
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from typing import Any

KEV_SOURCE_ID = "cisa-kev"
CVE_LIST_SOURCE_ID = "cve-list"
EPSS_SOURCE_ID = "epss"
NVD_SOURCE_ID = "nvd"
ATTACK_SOURCE_ID = "mitre-attack"
MAPPINGS_SOURCE_ID = "ctid-mappings"
ACTORS_SOURCE_ID = "misp-threat-actors"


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


@dataclass(frozen=True, slots=True)
class NvdAnalysis:
    """What NVD itself says about a CVE. It may have said nothing yet, as its status tells."""

    cve_id: str
    # In NVD's words, such as "Analyzed" or "Awaiting Analysis".
    status: str
    updated_at: datetime
    scores: tuple[CvssScore, ...]
    cwe_ids: tuple[str, ...]


def main_score(issuer: str, scores: Iterable[CvssScore], nvd: NvdAnalysis | None) -> CvssScore | None:
    """The issuer's score if it gave one, then any other in the CVE List, then NVD's. Newest version first."""
    listed = max(scores, key=lambda item: (item.provider == issuer, item.version), default=None)
    if listed is None and nvd is not None:
        return max(nvd.scores, key=lambda item: item.version, default=None)
    return listed


@dataclass(frozen=True, slots=True)
class EpssScore:
    """The estimated probability that a CVE is exploited within 30 days."""

    score: float
    # The share of all scored CVEs with the same or a lower score.
    percentile: float
    day: date
    model_version: str


@dataclass(frozen=True, slots=True)
class EpssPoint:
    day: date
    # None from the day on which the source stopped scoring the CVE.
    score: float | None
    model_version: str


def epss_history(
    changes: Mapping[date, float | None], model_starts: Mapping[date, str], last_day: date
) -> list[EpssPoint]:
    """The points of a score that stays the same between them.

    A model change adds a point even if the score did not move, so that each point's model is right until
    the next one.
    """
    starts = sorted(model_starts)
    points: list[EpssPoint] = []
    score: float | None = None
    for day in sorted({*changes, *starts, last_day}):
        score = changes.get(day, score)
        if points or day in changes:
            points.append(EpssPoint(day, score, model_starts[starts[bisect_right(starts, day) - 1]]))
    return points


class AttackKind(StrEnum):
    TACTIC = "tactic"
    TECHNIQUE = "technique"
    GROUP = "group"
    SOFTWARE = "software"
    CAMPAIGN = "campaign"
    MITIGATION = "mitigation"


class AttackRelationshipType(StrEnum):
    USES = "uses"
    MITIGATES = "mitigates"
    ATTRIBUTED_TO = "attributed-to"


@dataclass(frozen=True, slots=True)
class AttackReference:
    """A report that MITRE cites."""

    name: str
    citation: str
    url: str


@dataclass(frozen=True, slots=True)
class AttackObject:
    """A tactic, technique, group, software, campaign or mitigation of one ATT&CK release."""

    stix_id: str
    kind: AttackKind
    # Such as T1059.001. Unique within a kind only: retired mitigations share the ID of a technique.
    attack_id: str
    name: str
    description: str
    aliases: tuple[str, ...]
    # ATT&CK IDs of the tactics that a technique serves.
    tactics: tuple[str, ...]
    platforms: tuple[str, ...]
    # The technique that a sub-technique belongs to.
    parent_id: str | None
    # The object that took the place of a revoked one.
    replaced_by: str | None
    revoked: bool
    deprecated: bool
    url: str
    updated_at: datetime
    references: tuple[AttackReference, ...]


@dataclass(frozen=True, slots=True)
class AttackRelationship:
    stix_id: str
    type: AttackRelationshipType
    # STIX IDs of the two objects.
    source: str
    target: str
    description: str
    references: tuple[AttackReference, ...]


class TechniqueClaimType(StrEnum):
    """How the use of a vulnerability relates to a technique, in the words of the mapping's method."""

    # How the vulnerability is exploited.
    EXPLOITATION = "exploitation_technique"
    # What exploiting it gives at once.
    PRIMARY_IMPACT = "primary_impact"
    # What it then makes possible.
    SECONDARY_IMPACT = "secondary_impact"


@dataclass(frozen=True, slots=True)
class TechniqueClaim:
    """A source's statement that a CVE is exploited with a technique, or leads to one."""

    cve_id: str
    technique_id: str
    type: TechniqueClaimType
    comment: str
    # The reports that the source cites.
    report_urls: tuple[str, ...]
    # The ATT&CK release that the source had in mind.
    attack_version: str


@dataclass(frozen=True, slots=True)
class ActorRecord:
    """A threat actor as one source describes it."""

    name: str
    aliases: tuple[str, ...]
    # The reports that the source cites.
    report_urls: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CertificateListing:
    """A TLS certificate that a source links to malware (ADR-031)."""

    # The fingerprint, in lower case and without separators.
    sha1: str
    listed_at: datetime
    # In the source's words.
    reason: str
    # The malware family, if the reason names one.
    family: str | None
