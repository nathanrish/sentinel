"""A stand-in for the EPSS file host."""

import gzip
from collections.abc import Mapping
from datetime import date

from sentinel.ingestion.adapters.epss import CURRENT_URL, file_url
from sentinel.ingestion.domain import FetchError

MODEL = "v2026.06.15"


def score_file(day: date, scores: Mapping[str, float], model: str = MODEL) -> bytes:
    rows = [f"{cve_id},{score},{score / 2}" for cve_id, score in scores.items()]
    lines = [f"#model_version:{model},score_date:{day}T12:00:20Z", "cve,epss,percentile", *rows]
    return gzip.compress("\n".join([*lines, ""]).encode())


class EpssFiles:
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.requested: list[str] = []

    def publish(self, day: date, scores: Mapping[str, float], model: str = MODEL) -> None:
        self.files[file_url(day)] = self.files[CURRENT_URL] = score_file(day, scores, model)

    def fetch(self, url: str) -> bytes:
        self.requested.append(url)
        if url not in self.files:
            raise FetchError("The source answered HTTP 403.", 403)
        return self.files[url]
