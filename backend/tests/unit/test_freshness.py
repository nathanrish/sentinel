from datetime import UTC, datetime, timedelta

import pytest

from sentinel.provenance.domain import Freshness, freshness

NOW = datetime(2026, 12, 24, 12, tzinfo=UTC)
LIMIT = timedelta(hours=24)


@pytest.mark.case("S1-06.1")
@pytest.mark.parametrize(
    ("last_success", "expected"),
    [
        (None, Freshness.NEVER_COLLECTED),
        (NOW, Freshness.FRESH),
        (NOW - LIMIT, Freshness.FRESH),
        (NOW - LIMIT - timedelta(seconds=1), Freshness.STALE),
    ],
)
def test_freshness(last_success: datetime | None, expected: Freshness) -> None:
    assert freshness(last_success, LIMIT, NOW) is expected
