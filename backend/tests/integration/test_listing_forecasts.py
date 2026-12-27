import gzip
import io
import math
import zipfile
from collections.abc import Mapping
from datetime import UTC, date, datetime, timedelta
from http import HTTPStatus

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from tests.integration.conftest import Kev
from tests.kev_data import catalogue, entries
from tests.research_data import record

from sentinel.forecasting.listing import ListingModel
from sentinel.forecasting.listing_service import ListingForecastService
from sentinel.forecasting.models import ListingForecastDay, ListingScore, WithheldListingForecast
from sentinel.forecasting.registry import FIRST_MODEL, shipped_models
from sentinel.ingestion.adapters import cve_list, epss
from sentinel.ingestion.domain import FetchError
from sentinel.platform.db import SessionFactory
from sentinel.worker.new_cves import new_cve_reader

PUBLISHED = date(2026, 12, 21)
DAY_AFTER = date(2026, 12, 22)
CUTOFF = datetime(2026, 12, 23, tzinfo=UTC)
DAY_30_PASSED = datetime(2027, 1, 21, 3, tzinfo=UTC)
RISKY, QUIET, ALREADY_LISTED = "CVE-2026-1001", "CVE-2026-1002", "CVE-2026-1003"


def day_of_changes(records: Mapping[str, bytes]) -> bytes:
    content = io.BytesIO()
    with zipfile.ZipFile(content, "w") as archive:
        for cve_id, body in records.items():
            archive.writestr(f"deltaCves/{cve_id}.json", body)
    return content.getvalue()


def new_cves(day: date) -> bytes:
    published = f"{day}T10:00:00.000Z"
    return day_of_changes(
        {cve_id: record(cve_id, published, published) for cve_id in (RISKY, QUIET, ALREADY_LISTED)}
    )


def assessment(day: date) -> bytes:
    """What CISA adds on the day after publication."""
    changed = f"{day + timedelta(days=1)}T10:00:00.000Z"
    return day_of_changes({RISKY: record(RISKY, f"{day}T10:00:00.000Z", changed, exploitation="active")})


def scores(day: date, values: Mapping[str, float]) -> bytes:
    lines = [f"#model_version:v2025.03.14,score_date:{day}T00:00:00+0000", "cve,epss,percentile"]
    text = "\n".join([*lines, *(f"{cve_id},{value},0.5" for cve_id, value in values.items())])
    return gzip.compress(text.encode())


def listed(cve_id: str, added: str) -> dict[str, object]:
    return entries(1)[0] | {"cveID": cve_id, "dateAdded": added}


class Sources:
    """The daily files by address, and the time."""

    def __init__(
        self, session_factory: SessionFactory, models: Mapping[str, ListingModel] | None = None
    ) -> None:
        self.files = {
            cve_list.changes_url(PUBLISHED): new_cves(PUBLISHED),
            cve_list.changes_url(DAY_AFTER): assessment(PUBLISHED),
            epss.file_url(DAY_AFTER): scores(DAY_AFTER, {RISKY: 0.2, QUIET: 0.001, ALREADY_LISTED: 0.5}),
        }
        self.now = CUTOFF + timedelta(hours=4)
        self.service = ListingForecastService(
            session_factory,
            models or shipped_models(),
            new_cve_reader(session_factory, self.fetch),
            clock=lambda: self.now,
        )

    def fetch(self, url: str) -> bytes:
        if url not in self.files:
            raise FetchError("The source answered HTTP 403.", HTTPStatus.FORBIDDEN)
        return self.files[url]


@pytest.fixture
def sources(session_factory: SessionFactory) -> Sources:
    return Sources(session_factory)


def collect_kev(kev: Kev, at: datetime, *more: dict[str, object]) -> None:
    kev.now = at - timedelta(hours=1)
    kev.collect(catalogue([listed(ALREADY_LISTED, str(DAY_AFTER)), *more]))


def rows[T](session_factory: SessionFactory, model: type[T]) -> list[T]:
    with session_factory() as session:
        return list(session.scalars(select(model)))


@pytest.fixture
def issued(session_factory: SessionFactory, kev: Kev, sources: Sources) -> ListingForecastDay:
    collect_kev(kev, CUTOFF + timedelta(hours=3))
    sources.service.update()
    (day,) = rows(session_factory, ListingForecastDay)
    return day


@pytest.mark.case("P1-02.2")
def test_each_new_cve_gets_one_forecast_from_the_cutoff(issued: ListingForecastDay) -> None:
    assert issued.published_on == PUBLISHED
    assert issued.model_version == FIRST_MODEL
    assert issued.epss_model == "v2025.03.14"
    # The third was in KEV before the cutoff.
    assert set(issued.forecasts) == {RISKY, QUIET}
    # EPSS alone makes a factor of 1.5. The rest is CISA's assessment of the day after publication.
    assert issued.forecasts[RISKY][0] > 2 * issued.forecasts[QUIET][0]
    assert all(0 < value < 1 for pair in issued.forecasts.values() for value in pair)


@pytest.mark.case("P1-02.3")
def test_issued_day_stays_as_it_was(
    session_factory: SessionFactory, sources: Sources, issued: ListingForecastDay
) -> None:
    sources.files[epss.file_url(DAY_AFTER)] = scores(DAY_AFTER, {RISKY: 0.9, QUIET: 0.9})
    sources.now += timedelta(hours=6)
    sources.service.update()

    (day,) = rows(session_factory, ListingForecastDay)
    assert (day.issued_at, day.forecasts) == (issued.issued_at, issued.forecasts)
    for change in ("UPDATE listing_forecast_days SET base_rate = 0.5", "DELETE FROM listing_forecast_days"):
        with session_factory.begin() as session, pytest.raises(DBAPIError, match="append"):
            session.execute(text(change))


@pytest.mark.case("P1-02.4")
@pytest.mark.parametrize("missing", ["file", "KEV"])
def test_missed_day_is_withheld_for_good(
    session_factory: SessionFactory, kev: Kev, sources: Sources, issued: ListingForecastDay, missing: str
) -> None:
    next_cutoff = CUTOFF + timedelta(days=1)
    if missing == "file":
        collect_kev(kev, next_cutoff + timedelta(hours=3))
    for hours in (4, 11, 13, 14):
        sources.now = next_cutoff + timedelta(hours=hours)
        sources.service.update()
        withheld = rows(session_factory, WithheldListingForecast)
        assert len(withheld) == (1 if hours > 12 else 0)

    assert withheld[0].published_on == DAY_AFTER
    assert ("KEV" if missing == "KEV" else "files") in withheld[0].reason
    assert [day.published_on for day in rows(session_factory, ListingForecastDay)] == [issued.published_on]


@pytest.mark.usefixtures("kev")
def test_nothing_is_withheld_before_the_first_forecast(
    session_factory: SessionFactory, sources: Sources
) -> None:
    sources.now = CUTOFF + timedelta(days=3)
    sources.service.update()
    assert rows(session_factory, WithheldListingForecast) == []


def test_database_refuses_a_late_forecast(
    session_factory: SessionFactory, issued: ListingForecastDay
) -> None:
    late = ListingForecastDay(
        published_on=issued.published_on,
        model_version="other/1",
        issued_at=CUTOFF + timedelta(hours=12),
        run_id=issued.run_id,
        epss_model="v4",
        base_rate=0.001,
        forecasts={},
    )
    with pytest.raises(IntegrityError, match="issued_in_time"), session_factory.begin() as session:
        session.add(late)


@pytest.mark.case("P1-02.5")
def test_finished_day_is_scored_on_the_same_cves(
    session_factory: SessionFactory, kev: Kev, sources: Sources, issued: ListingForecastDay
) -> None:
    # Day 30 is 20 January. The other CVE is listed a day too late to count.
    collect_kev(kev, DAY_30_PASSED, listed(RISKY, "2027-01-20"), listed(QUIET, "2027-01-21"))
    sources.now = DAY_30_PASSED + timedelta(hours=1)
    for _ in range(2):
        sources.service.update()

    (score,) = rows(session_factory, ListingScore)
    (risky, epss_risky), (quiet, epss_quiet) = issued.forecasts[RISKY], issued.forecasts[QUIET]
    base = issued.base_rate
    assert (score.published_on, score.cves, score.listed) == (PUBLISHED, 2, [RISKY])
    assert score.expected == pytest.approx(risky + quiet)
    assert score.log_loss == pytest.approx(-math.log(risky) - math.log(1 - quiet))
    assert score.benchmark_log_loss == pytest.approx(-math.log(epss_risky) - math.log(1 - epss_quiet))
    assert score.base_rate_log_loss == pytest.approx(-math.log(base) - math.log(1 - base))


@pytest.mark.case("P1-02.6")
def test_day_is_not_scored_before_its_outcome_is_known(
    session_factory: SessionFactory, kev: Kev, sources: Sources, issued: ListingForecastDay
) -> None:
    assert issued.published_on == PUBLISHED
    # On day 30, and then after it with KEV as it was on day 30.
    collect_kev(kev, DAY_30_PASSED - timedelta(days=1), listed(RISKY, "2027-01-19"))
    for now in (DAY_30_PASSED - timedelta(hours=4), DAY_30_PASSED):
        sources.now = now
        sources.service.update()
        assert rows(session_factory, ListingScore) == []
