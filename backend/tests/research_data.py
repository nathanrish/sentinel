"""CVE records and simulated examples for the tests of the research code."""

import json
from collections.abc import Mapping
from datetime import date, datetime, timedelta
from typing import Any

import numpy as np

from sentinel.ingestion.adapters.epss import ScoreFile
from sentinel.intelligence.domain import KevEntry
from sentinel.research.archives import Archives
from sentinel.research.dataset import Example, Outcome


def record(cve_id: str, published: str, updated: str, exploitation: str = "none", **cna: Any) -> bytes:
    assessment = {"type": "ssvc", "content": {"options": [{"Exploitation": exploitation}]}}
    return json.dumps(
        {
            "cveMetadata": {
                "cveId": cve_id,
                "state": "PUBLISHED",
                "datePublished": published,
                "dateUpdated": updated,
            },
            "containers": {
                "cna": {
                    "providerMetadata": {"shortName": "acme"},
                    "descriptions": [{"lang": "en", "value": "A flaw."}],
                    "affected": [{"vendor": "Acme Inc.", "product": "Router"}],
                    "references": [{"url": "https://example.org/1", "tags": ["patch", "x_refsource_MISC"]}],
                }
                | cna,
                "adp": [
                    {
                        "providerMetadata": {"shortName": "CISA-ADP"},
                        "metrics": [{"other": assessment}],
                    }
                ],
            },
        }
    ).encode()


class Files:
    """Daily files in memory."""

    def __init__(
        self, records: Mapping[date, Mapping[str, bytes]], scores: Mapping[date, Mapping[str, float]]
    ) -> None:
        self._records = records
        self._scores = scores

    def records(self, day: date) -> dict[str, bytes] | None:
        return dict(self._records[day]) if day in self._records else None

    def scores(self, day: date) -> ScoreFile | None:
        if day not in self._scores:
            return None
        return ScoreFile(day, "v4", {key: (value, 0.5) for key, value in self._scores[day].items()}, ())

    def available_from(self, day: date) -> datetime:
        return Archives.available_from(day)


def kev(cve_id: str, added: date, vendor: str = "Acme") -> KevEntry:
    return KevEntry(cve_id, vendor, "Router", "Flaw", "A flaw.", "Update.", added, None, None, (), "")


def simulate(first: date, days: int, per_day: int, informative: bool, seed: int = 1) -> list[Example]:
    """CVEs whose risk follows EPSS, and also CISA's assessment if that is informative."""
    generator = np.random.default_rng(seed)
    examples = []
    for number in range(days * per_day):
        epss = float(generator.beta(0.5, 20))
        active = bool(generator.random() < 0.05)
        risk = min(0.9, 0.2 * epss + (0.4 if active and informative else 0.0))
        examples.append(
            Example(
                cve_id=f"CVE-2025-{10000 + number}",
                published_on=first + timedelta(days=number // per_day),
                outcome=Outcome.LISTED if generator.random() < risk else Outcome.NOT_LISTED,
                epss=epss,
                epss_model="v4" if number < days * per_day * 0.8 else "v5",
                issuer="acme",
                cvss_version="3.1",
                cvss_vector="CVSS:3.1/AV:N/AC:L",
                cvss_score=7.5,
                cwe_id="CWE-79",
                references=2,
                reference_tags="patch",
                vendor_kev_entries=0,
                exploitation="active" if active else "none",
            )
        )
    return examples
