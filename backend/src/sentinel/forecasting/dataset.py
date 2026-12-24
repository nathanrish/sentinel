"""Weekly counts of KEV additions."""

import hashlib
import json
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from sentinel.forecasting.domain import WEEK, week_start

# CISA loaded large batches of old CVEs in 2021 and 2022, which say nothing about later weeks.
FIRST_WEEK = date(2023, 1, 2)


@dataclass(frozen=True, slots=True)
class WeeklyCounts:
    first_week: date
    counts: tuple[int, ...]

    @property
    def sha256(self) -> str:
        content = json.dumps({"first_week": self.first_week.isoformat(), "counts": self.counts})
        return hashlib.sha256(content.encode()).hexdigest()


def count_weeks(listing_dates: Iterable[date], known_on: date) -> WeeklyCounts:
    """Count additions in each week that was complete on the given day. A week without any counts as zero."""
    end = week_start(known_on)
    by_week = Counter(week_start(day) for day in listing_dates)
    weeks = range(max(0, (end - FIRST_WEEK) // WEEK))
    return WeeklyCounts(FIRST_WEEK, tuple(by_week[FIRST_WEEK + index * WEEK] for index in weeks))
