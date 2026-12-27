"""Which new CVEs CISA will add to KEV by day 30: outcomes, and a trained model as plain numbers (ADR-033)."""

import json
import math
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum
from importlib.resources import files

from sentinel.intelligence.new_cves import DAY, NewCve, cutoff

# Counted from the day of publication, which is day 0.
HORIZON_DAYS = 30
CURRENT_MODEL = "kev-30d-logistic-1.json"
_SMALLEST_SCORE = 1e-5


class Outcome(StrEnum):
    LISTED = "listed"
    NOT_LISTED = "not listed"
    PENDING = "pending"


def outcome_known_on(published_on: date) -> date:
    """The first day on which the outcome is certain."""
    return published_on + timedelta(days=HORIZON_DAYS) + DAY


def outcome(published_on: date, listed_on: date | None, today: date) -> Outcome:
    """What followed for a CVE that was not in KEV at the cutoff."""
    if listed_on is not None and listed_on < outcome_known_on(published_on):
        if listed_on < cutoff(published_on).date():
            raise ValueError("The CVE was in KEV before the forecast.")
        return Outcome.LISTED
    return Outcome.NOT_LISTED if today >= outcome_known_on(published_on) else Outcome.PENDING


def numbers(cve: NewCve) -> dict[str, float]:
    """The inputs that are numbers. A missing value is 0, and an input of its own says so."""
    return {
        "EPSS": 0.0 if cve.epss is None else log_odds(cve.epss),
        "EPSS missing": float(cve.epss is None),
        "CVSS": cve.cvss_score or 0.0,
        "CVSS missing": float(cve.cvss_score is None),
        "references": math.log1p(cve.references),
        "KEV entries of the vendor": math.log1p(cve.vendor_kev_entries),
    }


def categories(cve: NewCve) -> set[str]:
    """The inputs that apply or do not."""
    parts = [part for part in cve.cvss_vector.split("/") if not part.startswith("CVSS:")]
    return {
        f"issuer {cve.issuer}",
        f"weakness {cve.cwe_id}",
        f"CVSS version {cve.cvss_version}",
        f"exploitation {cve.exploitation or 'not assessed'}",
        *(f"vector {part}" for part in parts),
        *(f"reference {tag}" for tag in cve.reference_tags.split()),
    }


def log_odds(share: float) -> float:
    kept = min(max(share, _SMALLEST_SCORE), 1 - _SMALLEST_SCORE)
    return math.log(kept / (1 - kept))


@dataclass(frozen=True, slots=True)
class ListingModel:
    """A logistic regression and what it is compared with, all from the same training data."""

    version: str
    dataset_sha256: str
    trained_until: str
    intercept: float
    # By input. One that is not here was too rare in training, and counts for nothing.
    weights: Mapping[str, float]
    benchmark_intercept: float
    benchmark_weight: float
    # Stands for a missing EPSS score, in log-odds.
    typical_epss: float
    base_rate: float

    def probability(self, cve: NewCve) -> float:
        inputs = numbers(cve) | dict.fromkeys(categories(cve), 1.0)
        return _share(
            self.intercept + math.fsum(self.weights.get(name, 0.0) * value for name, value in inputs.items())
        )

    def benchmark(self, cve: NewCve) -> float:
        """What EPSS says, turned into this target."""
        epss = self.typical_epss if cve.epss is None else log_odds(cve.epss)
        return _share(self.benchmark_intercept + self.benchmark_weight * epss)


def _share(value: float) -> float:
    return 1 / (1 + math.exp(-value))


def load_model(name: str = CURRENT_MODEL) -> ListingModel:
    content = files("sentinel.forecasting").joinpath("trained", name).read_text(encoding="utf-8")
    return ListingModel(**json.loads(content))
