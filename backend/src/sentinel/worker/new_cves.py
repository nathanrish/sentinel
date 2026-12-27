"""Puts together how the application reads new CVEs, for the forecasts of KEV within 30 days (ADR-033)."""

import logging
from collections.abc import Callable, Sequence
from datetime import date

from sqlalchemy import select

from sentinel.forecasting.listing_service import ListingForecastService, ReadDay
from sentinel.forecasting.registry import shipped_models
from sentinel.ingestion.new_cves import ListedInKev, RemoteFiles, read_day
from sentinel.intelligence.models import KevEntryRow
from sentinel.intelligence.new_cves import NewCve
from sentinel.platform.db import SessionFactory

logger = logging.getLogger(__name__)


def listing_forecasts(sessions: SessionFactory, fetch: Callable[[str], bytes]) -> ListingForecastService:
    return ListingForecastService(sessions, shipped_models(), new_cve_reader(sessions, fetch))


def new_cve_reader(sessions: SessionFactory, fetch: Callable[[str], bytes]) -> ReadDay:
    def read(published_on: date) -> Sequence[NewCve] | None:
        with sessions() as session:
            rows = session.execute(
                select(KevEntryRow.cve_id, KevEntryRow.vendor, KevEntryRow.date_added).where(
                    KevEntryRow.removed_at.is_(None)
                )
            ).all()
        kev = [ListedInKev(cve_id, vendor, added) for cve_id, vendor, added in rows]
        day = read_day(RemoteFiles(fetch), kev, published_on)
        if day is None:
            return None
        if day.left_out:
            logger.info("new CVEs left out", extra={"published_on": published_on, "reasons": day.left_out})
        return day.cves

    return read
