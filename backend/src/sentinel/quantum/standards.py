"""Standards for post-quantum cryptography and deadlines for moving to them, each with its authority.

A change needs the review in docs/security/standards-review.md.
"""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from sentinel.quantum.domain import Purpose

# The day on which every entry was last compared with its source.
CHECKED_ON = date(2026, 12, 27)

_NIST = "NIST"
_IR_8547 = "https://csrc.nist.gov/pubs/ir/8547/final"
_EO_14412 = (
    "https://www.federalregister.gov/documents/2026/06/25/2026-12909/"
    "securing-the-nation-against-advanced-cryptographic-attacks"
)
_CNSA_FAQ = "https://media.defense.gov/2022/Sep/07/2003071836/-1/-1/0/CSI_CNSA_2.0_FAQ_.PDF"
_EU_ROADMAP = (
    "https://digital-strategy.ec.europa.eu/en/news/eu-reinforces-its-cybersecurity-post-quantum-cryptography"
)
_US_AGENCIES = "US federal agencies, for high value assets and high impact systems"


class Status(StrEnum):
    FINAL = "final"
    IN_DEVELOPMENT = "in_development"


@dataclass(frozen=True, slots=True)
class Standard:
    id: str
    algorithm: str
    title: str
    purpose: Purpose
    status: Status
    authority: str
    url: str
    # None while it is in development.
    published_on: date | None = None


@dataclass(frozen=True, slots=True)
class Deadline:
    id: str
    by: date
    statement: str
    # Whom it binds. For everyone else it is a hint at most.
    binds: str
    authority: str
    source: str
    url: str


STANDARDS = (
    Standard(
        id="FIPS 203",
        algorithm="ML-KEM",
        title="Module-Lattice-Based Key-Encapsulation Mechanism Standard",
        purpose=Purpose.KEY_ESTABLISHMENT,
        status=Status.FINAL,
        authority=_NIST,
        url="https://csrc.nist.gov/pubs/fips/203/final",
        published_on=date(2024, 8, 13),
    ),
    Standard(
        id="FIPS 204",
        algorithm="ML-DSA",
        title="Module-Lattice-Based Digital Signature Standard",
        purpose=Purpose.SIGNATURE,
        status=Status.FINAL,
        authority=_NIST,
        url="https://csrc.nist.gov/pubs/fips/204/final",
        published_on=date(2024, 8, 13),
    ),
    Standard(
        id="FIPS 205",
        algorithm="SLH-DSA",
        title="Stateless Hash-Based Digital Signature Standard",
        purpose=Purpose.SIGNATURE,
        status=Status.FINAL,
        authority=_NIST,
        url="https://csrc.nist.gov/pubs/fips/205/final",
        published_on=date(2024, 8, 13),
    ),
    Standard(
        id="FIPS 206",
        algorithm="FN-DSA",
        title="A signature standard derived from FALCON",
        purpose=Purpose.SIGNATURE,
        status=Status.IN_DEVELOPMENT,
        authority=_NIST,
        url=_IR_8547,
    ),
    Standard(
        id="HQC",
        algorithm="HQC",
        title="A second way to establish keys, as an alternative to ML-KEM",
        purpose=Purpose.KEY_ESTABLISHMENT,
        status=Status.IN_DEVELOPMENT,
        authority=_NIST,
        url=_IR_8547,
    ),
)

# In the order of their dates.
DEADLINES = (
    Deadline(
        id="eu-start",
        by=date(2026, 12, 31),
        statement="All member states should have started their transition.",
        binds="EU member states, as a recommendation",
        authority="European Commission",
        source="Coordinated implementation roadmap of the NIS Cooperation Group",
        url=_EU_ROADMAP,
    ),
    Deadline(
        id="us-nss-new",
        by=date(2027, 1, 1),
        statement="New acquisitions must support the algorithms of CNSA 2.0, unless otherwise noted.",
        binds="Owners and suppliers of US national security systems",
        authority="NSA",
        source="CNSA 2.0 and Quantum Computing FAQ, version 2.1",
        url=_CNSA_FAQ,
    ),
    Deadline(
        id="nist-deprecated",
        by=date(2030, 12, 31),
        statement="RSA, ECDSA, EdDSA, Diffie-Hellman and ECDH are deprecated after 2030: whoever still uses "
        "them accepts a risk.",
        binds="US federal agencies, and everyone who follows NIST's standards",
        authority=_NIST,
        source="IR 8547",
        url=_IR_8547,
    ),
    Deadline(
        id="eu-critical",
        by=date(2030, 12, 31),
        statement="Critical infrastructures should have moved as soon as possible, and by the end of 2030 at "
        "the latest.",
        binds="Critical infrastructures in the EU, as a recommendation",
        authority="European Commission",
        source="Coordinated implementation roadmap of the NIS Cooperation Group",
        url=_EU_ROADMAP,
    ),
    Deadline(
        id="us-key-establishment",
        by=date(2030, 12, 31),
        statement="Key establishment uses post-quantum cryptography.",
        binds=_US_AGENCIES,
        authority="President of the United States",
        source="Executive Order 14412, section 4(b)",
        url=_EO_14412,
    ),
    Deadline(
        id="us-signatures",
        by=date(2031, 12, 31),
        statement="Digital signatures use post-quantum cryptography.",
        binds=_US_AGENCIES,
        authority="President of the United States",
        source="Executive Order 14412, section 4(b)",
        url=_EO_14412,
    ),
    Deadline(
        id="nist-disallowed",
        by=date(2035, 12, 31),
        statement="RSA, ECDSA, EdDSA, Diffie-Hellman and ECDH are disallowed after 2035.",
        binds="US federal agencies, and everyone who follows NIST's standards",
        authority=_NIST,
        source="IR 8547",
        url=_IR_8547,
    ),
)
