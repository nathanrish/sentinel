"""Read access to vulnerabilities."""

import re
from collections.abc import Collection
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from sqlalchemy import ColumnElement, Integer, Select, cast, false, func, or_, outerjoin, select
from sqlalchemy.dialects.postgresql import ARRAY, TEXT, distinct_on
from sqlalchemy.orm import Session, defer

from sentinel.intelligence.domain import (
    KEV_SOURCE_ID,
    EpssPoint,
    EpssScore,
    KevEventType,
    NvdAnalysis,
    Severity,
    epss_history,
)
from sentinel.intelligence.models import (
    CVE_SEARCH_DOCUMENT,
    CveRecordRow,
    EpssBlockRow,
    EpssChangeRow,
    EpssDayRow,
    KevEntryRow,
    NvdBlockRow,
    read_nvd_entry,
)
from sentinel.provenance.models import Event, Evidence, RawRecord

# The start of a shorter word would match most of the list.
_SHORTEST_PREFIX = 3
_START_OF_CVE_ID = re.compile(r"cve-?[\d-]*", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class VulnerabilityFilter:
    # Only what CISA lists as exploited, or every CVE.
    exploited_only: bool = True
    search: str | None = None
    severity: Severity | None = None
    cwe_id: str | None = None
    published_from: date | None = None
    published_to: date | None = None
    ransomware_only: bool = False
    added_from: date | None = None
    added_to: date | None = None
    include_removed: bool = False


@dataclass(frozen=True, slots=True)
class Vulnerability:
    """What is known about a CVE. At least one of the two is present."""

    kev: KevEntryRow | None
    record: CveRecordRow | None


# The two columns sort differently, so a comparison has to name one order.
_SAME_CVE = KevEntryRow.cve_id == CveRecordRow.cve_id.collate("C")


def list_vulnerabilities(
    session: Session, criteria: VulnerabilityFilter, limit: int, offset: int
) -> tuple[list[Vulnerability], int]:
    if criteria.exploited_only:
        source = outerjoin(KevEntryRow, CveRecordRow, _SAME_CVE)
        order: tuple[ColumnElement[Any], ...] = (KevEntryRow.date_added.desc(), KevEntryRow.cve_id.desc())
    else:
        source = outerjoin(CveRecordRow, KevEntryRow, _SAME_CVE)
        order = (CveRecordRow.published_at.desc().nulls_last(), CveRecordRow.cve_id.desc())
    conditions = _conditions(criteria)
    if criteria.search and not criteria.exploited_only:
        matches = (
            select(CveRecordRow.cve_id, CveRecordRow.published_at).select_from(source).where(*conditions)
        )
        return _search_page(session, matches, limit, offset)
    total = session.scalar(select(func.count()).select_from(source).where(*conditions)) or 0
    rows = session.execute(
        select(KevEntryRow, CveRecordRow)
        .select_from(source)
        .where(*conditions)
        .order_by(*order)
        .limit(limit)
        .offset(offset)
        .options(defer(CveRecordRow.details), defer(CveRecordRow.description))
    )
    return [Vulnerability(kev, record) for kev, record in rows], total


def _search_page(
    session: Session, matches: Select[str, datetime | None], limit: int, offset: int
) -> tuple[list[Vulnerability], int]:
    """Collect every match once, and take both the total and the page from that.

    Without this, PostgreSQL looks for the page by reading the list from the newest record on, and
    builds the search text of each one again. For a word of few records that is most of the list.
    """
    found = matches.cte("found").prefix_with("MATERIALIZED")
    total = select(func.count()).select_from(found).scalar_subquery()
    page = session.execute(
        select(found.c.cve_id, total)
        .order_by(found.c.published_at.desc().nulls_last(), found.c.cve_id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    if not page:
        # Past the last page there is no row that could carry the total.
        return [], (session.scalar(select(total)) or 0) if offset else 0
    known = find_vulnerabilities(session, [cve_id for cve_id, _ in page])
    return [known[cve_id] for cve_id, _ in page], page[0][1]


def _conditions(criteria: VulnerabilityFilter) -> list[ColumnElement[Any]]:
    conditions: list[ColumnElement[Any]] = []
    if criteria.exploited_only and not criteria.include_removed:
        conditions.append(KevEntryRow.removed_at.is_(None))
    if criteria.search:
        search = _search_kev if criteria.exploited_only else _search_records
        conditions.append(search(criteria.search))
    if criteria.severity:
        conditions.append(CveRecordRow.cvss_severity == criteria.severity)
    if criteria.cwe_id:
        conditions.append(CveRecordRow.cwe_ids.contains([criteria.cwe_id]))
    if criteria.published_from:
        conditions.append(CveRecordRow.published_at >= _start_of(criteria.published_from))
    if criteria.published_to:
        conditions.append(CveRecordRow.published_at < _start_of(criteria.published_to) + timedelta(days=1))
    if criteria.ransomware_only:
        conditions.append(KevEntryRow.known_ransomware_use.is_(True))
    if criteria.added_from:
        conditions.append(KevEntryRow.date_added >= criteria.added_from)
    if criteria.added_to:
        conditions.append(KevEntryRow.date_added <= criteria.added_to)
    return conditions


def _start_of(day: date) -> datetime:
    return datetime.combine(day, time(), UTC)


def _search_kev(text: str) -> ColumnElement[Any]:
    columns = (KevEntryRow.cve_id, KevEntryRow.vendor, KevEntryRow.product, KevEntryRow.name)
    return or_(*(column.icontains(text, autoescape=True) for column in columns))


def _search_records(text: str) -> ColumnElement[Any]:
    """Match the start of an ID, or records that hold every word. Too many records to scan each one."""
    if _START_OF_CVE_ID.fullmatch(text):
        return CveRecordRow.cve_id.startswith(text.upper(), autoescape=True)
    words = re.findall(r"\w+", text)
    if not words:
        return false()
    # Each word is letters and digits only, so it cannot be read as an operator.
    query = " & ".join(f"{word}:*" if len(word) >= _SHORTEST_PREFIX else word for word in words)
    return CVE_SEARCH_DOCUMENT.bool_op("@@")(func.to_tsquery(query))


def get_vulnerability(session: Session, cve_id: str) -> Vulnerability | None:
    kev, record = session.get(KevEntryRow, cve_id), session.get(CveRecordRow, cve_id)
    return Vulnerability(kev, record) if kev or record else None


def find_vulnerabilities(session: Session, cve_ids: Collection[str]) -> dict[str, Vulnerability]:
    """What is known about each of these CVEs, by ID, without the long texts. An unknown one is left out."""
    records = {
        row.cve_id: row
        for row in session.scalars(
            select(CveRecordRow)
            .where(CveRecordRow.cve_id.in_(cve_ids))
            .options(defer(CveRecordRow.description), defer(CveRecordRow.details))
        )
    }
    listed = {
        row.cve_id: row for row in session.scalars(select(KevEntryRow).where(KevEntryRow.cve_id.in_(cve_ids)))
    }
    return {
        cve_id: Vulnerability(listed.get(cve_id), records.get(cve_id))
        for cve_id in cve_ids
        if cve_id in listed or cve_id in records
    }


def get_nvd_analysis(session: Session, cve_id: str) -> NvdAnalysis | None:
    block = session.get(NvdBlockRow, cve_id[:-3])
    entry = block.entries.get(cve_id[-3:]) if block else None
    return read_nvd_entry(cve_id, entry) if entry else None


def current_epss(session: Session, cve_ids: Collection[str]) -> dict[str, EpssScore]:
    """The latest score of each CVE that has one."""
    latest = session.scalars(select(EpssDayRow).order_by(EpssDayRow.day.desc()).limit(1)).first()
    if latest is None:
        return {}
    wanted = select(func.unnest(cast(list(cve_ids), ARRAY(TEXT))).label("cve_id")).subquery()
    position = cast(func.right(wanted.c.cve_id, 3), Integer) + 1
    rows = session.execute(
        select(wanted.c.cve_id, EpssBlockRow.scores[position], EpssBlockRow.percentiles[position]).join(
            EpssBlockRow, EpssBlockRow.prefix == func.left(wanted.c.cve_id, -3).collate("C")
        )
    )
    return {
        cve_id: EpssScore(score, percentile, latest.day, latest.model_version)
        for cve_id, score, percentile in rows
        if score is not None
    }


def get_epss_history(session: Session, cve_id: str) -> list[EpssPoint]:
    """Empty if the CVE never had a score, or if its history is not kept (ADR-019)."""
    changes = {
        day: score
        for day, score in session.execute(
            select(EpssChangeRow.day, EpssChangeRow.score).where(EpssChangeRow.cve_id == cve_id)
        )
    }
    if not changes:
        return []
    days = session.execute(select(EpssDayRow.day, EpssDayRow.model_version).order_by(EpssDayRow.day)).all()
    model_starts: dict[date, str] = {}
    previous = None
    for day, version in days:
        if version != previous:
            model_starts[day] = previous = version
    return epss_history(changes, model_starts, last_day=days[-1].day)


def list_kev_dates_as_of(session: Session, moment: datetime) -> list[date]:
    """The listing date of every entry that was in the catalogue at that moment, as SENTINEL saw it."""
    latest = (
        select(Event.event_type, RawRecord.payload["dateAdded"].astext.label("date_added"))
        .join(Evidence, Evidence.event_id == Event.id)
        .join(RawRecord, RawRecord.id == Evidence.raw_record_id)
        .where(
            RawRecord.source_id == KEV_SOURCE_ID,
            Event.event_type.in_(list(KevEventType)),
            Event.observed_at <= moment,
        )
        .ext(distinct_on(Event.entity_id))
        .order_by(Event.entity_id, Event.observed_at.desc())
        .subquery()
    )
    rows = session.scalars(select(latest.c.date_added).where(latest.c.event_type != KevEventType.REMOVED))
    return [date.fromisoformat(value) for value in rows]
