"""The new CVEs that analysts should read first."""

from datetime import date, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict

from sentinel.api.access import AnalystDep
from sentinel.api.dependencies import SessionDep
from sentinel.api.errors import Problem
from sentinel.api.routes.vulnerabilities import VulnerabilitySummary, summaries
from sentinel.forecasting import reading_list
from sentinel.forecasting.registry import serving_version

router = APIRouter(prefix="/reading-list", tags=["forecasts"])

_GUARDED: dict[int | str, dict[str, Any]] = {401: {"model": Problem}, 403: {"model": Problem}}


class ReadingListRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    first_day: date
    last_day: date
    # CVEs that CISA added to KEV by day 30, and those of them that were on the lists.
    listed: int
    found: int
    found_by_epss: int


class ReadingListItem(BaseModel):
    cve_id: str
    # Null while the CVE List has not been collected that far.
    vulnerability: VulnerabilitySummary | None


class ReadingListDay(BaseModel):
    published_on: date
    model_version: str
    issued_at: datetime
    # New CVEs of the day. The items are those to read first, in this order.
    published: int
    items: list[ReadingListItem]


class MissingReadingListDay(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    published_on: date
    reason: str


class ReadingList(BaseModel):
    # The share of each day's new CVEs that is on its list.
    share: float
    model_version: str
    # What the lists of this model would have found in past months. Null for a model without such a test.
    tested: ReadingListRecord | None
    # What SENTINEL's own lists have found. Null until day 30 of the first has passed.
    live: ReadingListRecord | None
    days: list[ReadingListDay]
    missing: list[MissingReadingListDay]


@router.get("", responses=_GUARDED)
def get_reading_list(
    session: SessionDep, _: AnalystDep, days: Annotated[int, Query(ge=1, le=30)] = 7
) -> ReadingList:
    """The new CVEs of the last days that the forecasts put first. The probabilities are not shown."""
    found = reading_list.reading_days(session, days)
    model = serving_version(session)
    known = summaries(session, {cve_id for day in found for cve_id in day.cve_ids})
    tested, live = reading_list.TESTED.get(model), reading_list.live_record(session, model)
    return ReadingList(
        share=reading_list.SHARE,
        model_version=model,
        tested=ReadingListRecord.model_validate(tested) if tested else None,
        live=ReadingListRecord.model_validate(live) if live else None,
        days=[
            ReadingListDay(
                published_on=day.published_on,
                model_version=day.model_version,
                issued_at=day.issued_at,
                published=day.published,
                items=[
                    ReadingListItem(cve_id=cve_id, vulnerability=known.get(cve_id)) for cve_id in day.cve_ids
                ],
            )
            for day in found
        ],
        missing=[
            MissingReadingListDay.model_validate(day)
            for day in (reading_list.missing_days(session, found[-1].published_on) if found else [])
        ],
    )
