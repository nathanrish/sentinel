"""The overview of everything collected, built after each collection and stored as one row (ADR-021)."""

from datetime import UTC, date, datetime, time, timedelta
from typing import Any, Literal

from pydantic import BaseModel
from sqlalchemy import CheckConstraint, DateTime, Integer, case, cast, func, select
from sqlalchemy.dialects.postgresql import JSONB, distinct_on, insert
from sqlalchemy.orm import Mapped, Session, aliased, mapped_column

from sentinel.intelligence.domain import Severity
from sentinel.intelligence.models import CveRecordRow, EpssChangeRow, EpssDayRow, KevEntryRow
from sentinel.intelligence.queries import current_epss
from sentinel.platform.db import REBUILT, Base, SessionFactory

# Change this whenever the shape of the overview changes. An older row is then no longer used.
FORMAT = 1

WEEKS = 53
# Half a point of CVSS each. The last one also holds the score 10.
SCORE_BANDS = 20
RISE_WINDOW = timedelta(days=7)
RISES = 10


class OverviewRow(Base):
    __tablename__ = "overviews"
    __table_args__ = (CheckConstraint("id = 1", name="single_row"), REBUILT)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    format: Mapped[int]
    built_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    content: Mapped[dict[str, Any]] = mapped_column(JSONB)


class SeverityCount(BaseModel):
    # Null for CVEs that no provider has scored.
    severity: Severity | None
    count: int


class LandscapeWeek(BaseModel):
    week_start: date
    # CVEs published in this week, by main CVSS score in steps of half a point.
    scored: list[int]
    unscored: int


class ExploitedCve(BaseModel):
    """An entry that CISA lists, with the separate signals of other sources."""

    cve_id: str
    name: str
    vendor: str
    product: str
    date_added: date
    ransomware_use: Literal["known", "unknown"]
    cwes: list[str]
    published_on: date | None
    cvss_score: float | None
    cvss_severity: Severity | None
    cvss_version: str | None
    cvss_provider: str | None
    epss_score: float | None


class EpssRise(BaseModel):
    cve_id: str
    name: str | None
    before: float
    after: float
    exploited: bool


class EpssSummary(BaseModel):
    day: date
    model_version: str
    rises_since: date
    # Null when the model changed since that day, because scores of two models are not comparable.
    rises: list[EpssRise] | None


class Overview(BaseModel):
    built_at: datetime
    # Published CVEs in the CVE List as collected so far, without rejected ones.
    severities: list[SeverityCount]
    landscape: list[LandscapeWeek]
    exploited: list[ExploitedCve]
    # Null when EPSS has not been collected.
    epss: EpssSummary | None


def read_overview(session: Session, now: datetime) -> Overview:
    """The stored overview, or a new one if none of this format is stored."""
    row = session.get(OverviewRow, 1)
    if row is None or row.format != FORMAT:
        return build_overview(session, now)
    return Overview.model_validate(row.content)


def refresh_overview(sessions: SessionFactory) -> None:
    with sessions.begin() as session:
        overview = build_overview(session, datetime.now(UTC))
        values = {
            "format": FORMAT,
            "built_at": overview.built_at,
            "content": overview.model_dump(mode="json"),
        }
        session.execute(
            insert(OverviewRow)
            .values(id=1, **values)
            .on_conflict_do_update(index_elements=[OverviewRow.id], set_=values)
        )


def build_overview(session: Session, now: datetime) -> Overview:
    severities, landscape = _count_cves(session, now.astimezone(UTC).date())
    return Overview(
        built_at=now,
        severities=severities,
        landscape=landscape,
        exploited=_list_exploited(session),
        epss=_summarise_epss(session),
    )


def _count_cves(session: Session, today: date) -> tuple[list[SeverityCount], list[LandscapeWeek]]:
    """Count in one pass, because each one reads the whole list."""
    this_week = today - timedelta(days=today.weekday())
    first_week = this_week - (WEEKS - 1) * timedelta(days=7)
    recent = CveRecordRow.published_at >= datetime.combine(first_week, time(), UTC)
    week = case((recent, func.date_trunc("week", CveRecordRow.published_at)))
    # Not LEAST, which would put the CVEs without a score in the last band.
    top = CveRecordRow.cvss_score * 2 >= SCORE_BANDS - 1
    band = case(
        (recent & top, SCORE_BANDS - 1), (recent, cast(func.floor(CveRecordRow.cvss_score * 2), Integer))
    )
    rows = session.execute(
        select(
            CveRecordRow.cvss_severity.label("severity"),
            week.label("week"),
            band.label("band"),
            func.count().label("count"),
        )
        .where(CveRecordRow.rejected.is_(False))
        .group_by("severity", "week", "band")
    ).all()
    if not rows:
        return [], []

    totals: dict[Severity | None, int] = {}
    weeks = {
        day: LandscapeWeek(week_start=day, scored=[0] * SCORE_BANDS, unscored=0)
        for day in (first_week + index * timedelta(days=7) for index in range(WEEKS))
    }
    for name, start, position, count in rows:
        severity = Severity(name) if name else None
        totals[severity] = totals.get(severity, 0) + count
        # A record may carry a publication date that is still to come.
        column = weeks.get(start.date()) if start else None
        if column is None:
            continue
        if position is None:
            column.unscored += count
        else:
            column.scored[position] += count
    order = [*reversed(Severity), None]
    counts = [SeverityCount(severity=item, count=totals[item]) for item in order if item in totals]
    return counts, list(weeks.values())


def _list_exploited(session: Session) -> list[ExploitedCve]:
    rows = session.execute(
        select(
            KevEntryRow.cve_id,
            KevEntryRow.name,
            KevEntryRow.vendor,
            KevEntryRow.product,
            KevEntryRow.date_added,
            KevEntryRow.known_ransomware_use,
            KevEntryRow.cwes,
            CveRecordRow.published_at,
            CveRecordRow.cvss_score,
            CveRecordRow.cvss_severity,
            CveRecordRow.cvss_version,
            CveRecordRow.cvss_provider,
        )
        .outerjoin(CveRecordRow, KevEntryRow.cve_id == CveRecordRow.cve_id.collate("C"))
        .where(KevEntryRow.removed_at.is_(None))
        .order_by(KevEntryRow.date_added.desc(), KevEntryRow.cve_id.desc())
    ).all()
    epss = current_epss(session, [row.cve_id for row in rows])
    return [
        ExploitedCve(
            cve_id=row.cve_id,
            name=row.name,
            vendor=row.vendor,
            product=row.product,
            date_added=row.date_added,
            ransomware_use="known" if row.known_ransomware_use else "unknown",
            cwes=row.cwes,
            published_on=row.published_at.date() if row.published_at else None,
            cvss_score=row.cvss_score,
            cvss_severity=row.cvss_severity,
            cvss_version=row.cvss_version,
            cvss_provider=row.cvss_provider,
            epss_score=epss[row.cve_id].score if row.cve_id in epss else None,
        )
        for row in rows
    ]


def _summarise_epss(session: Session) -> EpssSummary | None:
    latest = session.scalars(select(EpssDayRow).order_by(EpssDayRow.day.desc()).limit(1)).first()
    if latest is None:
        return None
    since = latest.day - RISE_WINDOW
    models = set(session.scalars(select(EpssDayRow.model_version).where(EpssDayRow.day >= since)))
    return EpssSummary(
        day=latest.day,
        model_version=latest.model_version,
        rises_since=since,
        rises=_list_rises(session, since) if len(models) == 1 else None,
    )


def _list_rises(session: Session, since: date) -> list[EpssRise]:
    """The CVEs whose score rose most since that day, among those whose history is kept (ADR-019)."""
    after = (
        select(EpssChangeRow.cve_id, EpssChangeRow.score)
        .where(EpssChangeRow.day > since)
        .ext(distinct_on(EpssChangeRow.cve_id))
        .order_by(EpssChangeRow.cve_id, EpssChangeRow.day.desc())
        .subquery()
    )
    earlier = aliased(EpssChangeRow)
    before = (
        select(earlier.score)
        .where(earlier.cve_id == after.c.cve_id, earlier.day <= since)
        .order_by(earlier.day.desc())
        .limit(1)
        .lateral()
    )
    rise = after.c.score - before.c.score
    rows = session.execute(
        select(after.c.cve_id, CveRecordRow.name, before.c.score, after.c.score, KevEntryRow.cve_id)
        .join(before, rise > 0)
        .outerjoin(CveRecordRow, CveRecordRow.cve_id == after.c.cve_id)
        .outerjoin(
            KevEntryRow,
            (KevEntryRow.cve_id == after.c.cve_id.collate("C")) & KevEntryRow.removed_at.is_(None),
        )
        .order_by(rise.desc(), after.c.cve_id)
        .limit(RISES)
    )
    return [
        EpssRise(cve_id=cve_id, name=name, before=old, after=new, exploited=listed is not None)
        for cve_id, name, old, new, listed in rows
    ]
