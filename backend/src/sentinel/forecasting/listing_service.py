"""Forecasts which new CVEs enter KEV, day by day, and scores the forecasts. Nothing shows them (ADR-033)."""

import logging
import math
from collections.abc import Callable, Iterable, Sequence
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from sentinel.forecasting.domain import start_of
from sentinel.forecasting.listing import ListingModel, Outcome, outcome, outcome_known_on
from sentinel.forecasting.models import ListingForecastDay, ListingScore, WithheldListingForecast
from sentinel.intelligence.domain import KEV_SOURCE_ID
from sentinel.intelligence.models import KevEntryRow
from sentinel.intelligence.new_cves import DAY, NewCve, cutoff
from sentinel.platform.db import SessionFactory
from sentinel.provenance.queries import first_complete_run_since

logger = logging.getLogger(__name__)

# CISA adds entries during working hours in the USA. A forecast is due before that.
TIME_TO_ISSUE = timedelta(hours=12)

# Returns the CVEs of a publication day, or None while a file is missing.
ReadDay = Callable[[date], Sequence[NewCve] | None]


class ListingForecastService:
    def __init__(
        self,
        sessions: SessionFactory,
        model: ListingModel,
        read_day: ReadDay,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._sessions = sessions
        self._model = model
        self._read_day = read_day
        self._clock = clock

    def update(self) -> None:
        """Score what is known, record what was missed, then forecast the newest day. Safe to repeat."""
        now = self._clock()
        newest = now.astimezone(UTC).date() - 2 * DAY
        in_time = now < cutoff(newest) + TIME_TO_ISSUE
        self._score_finished(now)
        self._withhold_missed(newest - DAY if in_time else newest, now)
        if in_time:
            self._issue(newest, now)

    def _issue(self, published_on: date, now: datetime) -> None:
        with self._sessions() as session:
            done = session.get(ListingForecastDay, (published_on, self._model.version))
            run_id = _kev_run_since(session, cutoff(published_on))
        if done or run_id is None:
            return
        # The download takes a while, so no connection waits for it.
        cves = self._read_day(published_on)
        if not cves:
            logger.info("forecasts for new CVEs wait for the files", extra={"published_on": published_on})
            return
        with self._sessions.begin() as session:
            session.execute(
                insert(ListingForecastDay)
                .values(
                    published_on=published_on,
                    model_version=self._model.version,
                    issued_at=now,
                    run_id=run_id,
                    epss_model=cves[0].epss_model,
                    base_rate=self._model.base_rate,
                    forecasts={
                        cve.cve_id: [
                            _rounded(self._model.probability(cve)),
                            _rounded(self._model.benchmark(cve)),
                        ]
                        for cve in cves
                    },
                )
                .on_conflict_do_nothing()
            )
        logger.info("new CVEs forecast", extra={"published_on": published_on, "cves": len(cves)})

    def _withhold_missed(self, last: date, now: datetime) -> None:
        """Record each day up to this one that has no forecast, since the model's first."""
        with self._sessions.begin() as session:
            version = self._model.version
            issued = set(
                session.scalars(
                    select(ListingForecastDay.published_on).where(ListingForecastDay.model_version == version)
                )
            )
            recorded = set(
                session.scalars(
                    select(WithheldListingForecast.published_on).where(
                        WithheldListingForecast.model_version == version
                    )
                )
            )
            if not issued:
                return
            first = min(issued)
            for number in range((last - first).days + 1):
                day = first + number * DAY
                if day not in issued | recorded:
                    self._withhold(session, day, now)

    def _withhold(self, session: Session, published_on: date, now: datetime) -> None:
        due = cutoff(published_on) + TIME_TO_ISSUE
        run = first_complete_run_since(session, KEV_SOURCE_ID, cutoff(published_on))
        if run is None or run.started_at >= due:
            reason = "KEV was not collected completely in time."
        else:
            reason = "The daily files of the CVE List and EPSS were not read in time."
        logger.warning("forecasts withheld", extra={"published_on": published_on, "reason": reason})
        session.add(
            WithheldListingForecast(
                published_on=published_on,
                model_version=self._model.version,
                recorded_at=now,
                reason=reason,
            )
        )

    def _score_finished(self, now: datetime) -> None:
        """Score each day of every model whose day 30 has passed, from the first collection after it."""
        with self._sessions.begin() as session:
            days = session.scalars(
                select(ListingForecastDay)
                .where(
                    ~select(ListingScore)
                    .where(
                        ListingScore.published_on == ListingForecastDay.published_on,
                        ListingScore.model_version == ListingForecastDay.model_version,
                    )
                    .exists()
                )
                .order_by(ListingForecastDay.published_on)
            )
            for day in days:
                known_on = outcome_known_on(day.published_on)
                run_id = _kev_run_since(session, start_of(known_on)) if now >= start_of(known_on) else None
                if run_id is not None:
                    self._score(session, day, run_id, now)

    @staticmethod
    def _score(session: Session, day: ListingForecastDay, run_id: UUID, now: datetime) -> None:
        added = session.execute(
            select(KevEntryRow.cve_id, KevEntryRow.date_added).where(
                KevEntryRow.date_added >= cutoff(day.published_on).date(),
                KevEntryRow.date_added < outcome_known_on(day.published_on),
            )
        )
        listed = {
            cve_id
            for cve_id, added_on in added
            if cve_id in day.forecasts and outcome(day.published_on, added_on, now.date()) is Outcome.LISTED
        }
        model = [(probabilities[0], cve_id in listed) for cve_id, probabilities in day.forecasts.items()]
        benchmark = [(probabilities[1], cve_id in listed) for cve_id, probabilities in day.forecasts.items()]
        session.add(
            ListingScore(
                published_on=day.published_on,
                model_version=day.model_version,
                run_id=run_id,
                scored_at=now,
                cves=len(day.forecasts),
                listed=sorted(listed),
                expected=math.fsum(probability for probability, _ in model),
                log_loss=_log_loss(model),
                benchmark_log_loss=_log_loss(benchmark),
                base_rate_log_loss=_log_loss((day.base_rate, happened) for _, happened in model),
            )
        )
        logger.info("new CVEs scored", extra={"published_on": day.published_on, "listed": len(listed)})


def _kev_run_since(session: Session, moment: datetime) -> UUID | None:
    run = first_complete_run_since(session, KEV_SOURCE_ID, moment)
    return None if run is None else run.id


def _log_loss(forecasts: Iterable[tuple[float, bool]]) -> float:
    return math.fsum(
        -math.log(probability if happened else 1 - probability) for probability, happened in forecasts
    )


def _rounded(probability: float) -> float:
    """Six digits, which keeps a day small."""
    return float(f"{probability:.6g}")
