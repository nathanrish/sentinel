from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from tests.integration.conftest import Kev, SignIn
from tests.integration.test_listing_forecasts import (
    CUTOFF,
    DAY_30_PASSED,
    DAY_AFTER,
    PUBLISHED,
    QUIET,
    RISKY,
    Sources,
    collect_kev,
    listed,
)

from sentinel.accounts.domain import Role
from sentinel.forecasting.reading_list import first_to_read
from sentinel.forecasting.registry import FIRST_MODEL
from sentinel.platform.db import SessionFactory

URL = "/api/v1/reading-list"


@pytest.fixture
def sources(session_factory: SessionFactory, kev: Kev) -> Sources:
    sources = Sources(session_factory)
    collect_kev(kev, CUTOFF + timedelta(hours=3))
    sources.service.update()
    return sources


@pytest.mark.case("O5-01.1")
def test_highest_forecasts_come_first() -> None:
    scores = {f"CVE-2026-{number:04}": number / 1000 for number in range(41)}
    # 5% of 41, rounded up. Equal scores have a fixed order.
    assert first_to_read(scores) == ("CVE-2026-0040", "CVE-2026-0039", "CVE-2026-0038")
    assert first_to_read({"CVE-2026-0002": 0.1, "CVE-2026-0001": 0.1}) == ("CVE-2026-0001",)
    assert first_to_read({}) == ()


@pytest.mark.case("O5-01.2")
@pytest.mark.usefixtures("sources")
def test_list_is_for_analysts(secure_client: TestClient, sign_in: SignIn) -> None:
    assert secure_client.get(URL).status_code == 401
    sign_in(Role.VIEWER)
    assert secure_client.get(URL).status_code == 403


@pytest.mark.case("O5-01.1")
@pytest.mark.case("O5-01.3")
@pytest.mark.usefixtures("sources")
def test_list_shows_its_past_record_and_no_probability(secure_client: TestClient, sign_in: SignIn) -> None:
    sign_in(Role.ANALYST)
    answer = secure_client.get(URL)
    found = answer.json()

    [day] = found["days"]
    assert (day["published_on"], day["published"], day["model_version"]) == (str(PUBLISHED), 2, FIRST_MODEL)
    # The CVE List itself was not collected.
    assert day["items"] == [{"cve_id": RISKY, "vulnerability": None}]
    assert (found["tested"]["listed"], found["tested"]["found"], found["tested"]["found_by_epss"]) == (
        134,
        62,
        41,
    )
    assert found["live"] is None
    assert "probability" not in answer.text


@pytest.mark.case("O5-01.4")
def test_finished_days_count_what_the_list_found(
    secure_client: TestClient, sign_in: SignIn, kev: Kev, sources: Sources
) -> None:
    collect_kev(kev, DAY_30_PASSED, listed(RISKY, "2027-01-20"), listed(QUIET, "2027-01-19"))
    sources.now = DAY_30_PASSED + timedelta(hours=1)
    sources.service.update()

    sign_in(Role.ANALYST)
    found = secure_client.get(URL).json()

    # The list held one of the two. EPSS would have put the same one first.
    assert found["live"] == {
        "first_day": str(PUBLISHED),
        "last_day": str(PUBLISHED),
        "listed": 2,
        "found": 1,
        "found_by_epss": 1,
    }
    [item] = found["days"][0]["items"]
    assert item["vulnerability"]["kev"]["date_added"] == "2027-01-20"


@pytest.mark.case("O5-01.5")
def test_day_without_a_forecast_is_named(
    secure_client: TestClient, sign_in: SignIn, sources: Sources
) -> None:
    sources.now = CUTOFF + timedelta(days=1, hours=13)
    sources.service.update()

    sign_in(Role.ANALYST)
    found = secure_client.get(URL).json()

    assert [day["published_on"] for day in found["days"]] == [str(PUBLISHED)]
    [missing] = found["missing"]
    assert missing["published_on"] == str(DAY_AFTER)
    assert "KEV" in missing["reason"]
