"""Collects daily EPSS scores: the current ones of every CVE, and the days on which they changed (ADR-019)."""

import hashlib
import logging
from collections.abc import Callable, Iterable, Iterator, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from http import HTTPStatus
from itertools import batched
from typing import Any
from uuid import UUID

from sqlalchemy import CompoundSelect, Engine, delete, func, insert, select
from sqlalchemy.orm import Session

from sentinel.ingestion.adapters import epss
from sentinel.ingestion.adapters.epss import ScoreFile
from sentinel.ingestion.domain import FetchError, MalformedPayloadError
from sentinel.ingestion.fetching import Fetcher
from sentinel.ingestion.runs import CollectionResult, RunRecorder, utc_now
from sentinel.ingestion.storage import require_space
from sentinel.intelligence.models import (
    CveRecordRow,
    EpssBlockRow,
    EpssChangeRow,
    EpssDayRow,
    KevEntryRow,
)
from sentinel.platform.db import build_session_factory
from sentinel.provenance.domain import RunStatus

logger = logging.getLogger(__name__)

# Days saved together. An interrupted run repeats at most this many.
_DAYS_PER_BATCH = 8
_PARALLEL_FETCHES = 4
_ROWS_PER_INSERT = 5000
_BLOCK_SIZE = 1000
# The file host answers 403 for a file that does not exist.
_MISSING = {HTTPStatus.FORBIDDEN, HTTPStatus.NOT_FOUND}


@dataclass(frozen=True, slots=True)
class EpssOptions:
    backfill_days: int
    # History is kept for KEV entries and for CVEs published within this window, or for all without one.
    history_window: timedelta | None = None
    database_limit_mb: int | None = None


@dataclass(frozen=True, slots=True)
class _EpssSource:
    id: str = epss.SOURCE_ID
    name: str = epss.SOURCE_NAME
    homepage_url: str = epss.HOMEPAGE_URL
    licence: str = epss.LICENCE


@dataclass(frozen=True, slots=True)
class _File:
    content: ScoreFile
    sha256: bytes


@dataclass(slots=True)
class _Batch:
    """The rows of a few days. Only the last day's scores are held, because one file takes 100 MB."""

    last: ScoreFile
    days: list[dict[str, Any]] = field(default_factory=list)
    changes: list[dict[str, Any]] = field(default_factory=list)


class EpssCollector:
    def __init__(
        self,
        engine: Engine,
        fetcher: Fetcher,
        options: EpssOptions,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._runs = RunRecorder(engine, clock)
        self._sessions = build_session_factory(engine)
        self._fetcher = fetcher
        self._options = options
        self._clock = clock

    def collect(self) -> CollectionResult:
        return self._runs.record(_EpssSource(), self._run)

    def _run(self, run_id: UUID) -> None:
        require_space(self._sessions, self._options.database_limit_mb)
        latest = _parse(self._fetcher.fetch(epss.CURRENT_URL))
        with self._sessions.begin() as session:
            self._remove_old_history(session)
            last_day = session.scalar(select(func.max(EpssDayRow.day)))
        newest = latest.content.day
        first = last_day + timedelta(1) if last_day else newest - timedelta(self._options.backfill_days)
        # Most runs find no new day, and the state is several megabytes.
        changes = self._save_days(first, latest) if first <= newest else 0

        self._runs.update(
            run_id,
            status=RunStatus.SUCCEEDED,
            finished_at=self._clock(),
            retrieved_at=self._clock(),
            source_version=f"{latest.content.model_version}, {newest}",
            source_released_at=datetime.combine(newest, time(), UTC),
            records_seen=len(latest.content.scores),
            records_added=changes,
            records_changed=0,
            records_removed=0,
            records_rejected=len(latest.content.rejected),
        )
        logger.info(
            "collection succeeded", extra={"source": epss.SOURCE_ID, "day": newest, "changes": changes}
        )

    def _save_days(self, first: date, latest: "_File") -> int:
        with self._sessions() as session:
            state = _State(
                scores=_current_scores(session),
                tracked=self._tracked(session),
                with_history=set(session.scalars(select(EpssChangeRow.cve_id).distinct())),
            )
        changes = 0
        for batch in _batches(self._files(first, latest), state):
            require_space(self._sessions, self._options.database_limit_mb)
            with self._sessions.begin() as session:
                self._save(session, batch)
            changes += len(batch.changes)
        return changes

    def _files(self, first: date, latest: "_File") -> Iterator["_File"]:
        """Every published day that is not saved yet, oldest first."""

        def fetch(day: date) -> bytes | None:
            try:
                return self._fetcher.fetch(epss.file_url(day))
            except FetchError as error:
                if error.status not in _MISSING:
                    raise
                logger.warning("day not published", extra={"source": epss.SOURCE_ID, "day": day})
                return None

        newest = latest.content.day
        days = [first + timedelta(offset) for offset in range((newest - first).days)]
        with ThreadPoolExecutor(_PARALLEL_FETCHES) as pool:
            for group in batched(days, _PARALLEL_FETCHES, strict=False):
                for day, content in zip(group, pool.map(fetch, group), strict=True):
                    if content is None:
                        continue
                    file = _parse(content)
                    if file.content.day != day:
                        raise MalformedPayloadError(
                            f"The EPSS file for {day} holds the scores of {file.content.day}."
                        )
                    yield file
        if newest >= first:
            yield latest

    def _save(self, session: Session, batch: "_Batch") -> None:
        for part in batched(batch.changes, _ROWS_PER_INSERT, strict=False):
            session.execute(insert(EpssChangeRow), list(part))
        session.execute(insert(EpssDayRow), [day | {"retrieved_at": self._clock()} for day in batch.days])
        session.execute(delete(EpssBlockRow))
        session.execute(insert(EpssBlockRow), _blocks(batch.last.scores))

    def _tracked(self, session: Session) -> set[str] | None:
        """The CVEs that get a history. None means all of them."""
        ids = self._ids_with_history()
        return None if ids is None else set(session.scalars(ids))

    def _ids_with_history(self) -> CompoundSelect[str] | None:
        window = self._options.history_window
        if window is None:
            return None
        recent = select(CveRecordRow.cve_id).where(CveRecordRow.published_at >= self._clock() - window)
        return recent.union(select(KevEntryRow.cve_id.collate("C")))

    def _remove_old_history(self, session: Session) -> None:
        ids = self._ids_with_history()
        if ids is not None:
            session.execute(
                delete(EpssChangeRow)
                .where(EpssChangeRow.cve_id.not_in(ids))
                .execution_options(synchronize_session=False)
            )


@dataclass(slots=True)
class _State:
    """The scores after the last day that was applied."""

    scores: dict[str, float]
    tracked: set[str] | None
    with_history: set[str]

    def apply(self, file: ScoreFile) -> Iterator[tuple[str, float | None]]:
        """The scores that the file changes, for CVEs with a history."""
        new = {cve_id: score for cve_id, (score, _) in file.scores.items()}
        previous, self.scores = self.scores, new
        for cve_id in new if self.tracked is None else self.tracked & new.keys():
            if cve_id not in self.with_history or previous.get(cve_id) != new[cve_id]:
                self.with_history.add(cve_id)
                yield cve_id, new[cve_id]
        for cve_id in (previous.keys() - new.keys()) & self.with_history:
            yield cve_id, None


def _parse(content: bytes) -> _File:
    file = epss.parse_file(content)
    for rejected in file.rejected:
        logger.warning(
            "record rejected",
            extra={"source": epss.SOURCE_ID, "record_id": rejected.record_id, "reason": rejected.reason},
        )
    return _File(file, hashlib.sha256(content).digest())


def _batches(files: Iterable[_File], state: _State) -> Iterator[_Batch]:
    batch: _Batch | None = None
    for file in files:
        scores = file.content
        batch = batch or _Batch(scores)
        batch.last = scores
        batch.days.append(
            {"day": scores.day, "model_version": scores.model_version, "content_sha256": file.sha256}
        )
        batch.changes.extend(
            {"cve_id": cve_id, "day": scores.day, "score": score} for cve_id, score in state.apply(scores)
        )
        if len(batch.days) == _DAYS_PER_BATCH:
            yield batch
            batch = None
    if batch:
        yield batch


def _current_scores(session: Session) -> dict[str, float]:
    return {
        f"{prefix}{position:03}": score
        for prefix, scores in session.execute(select(EpssBlockRow.prefix, EpssBlockRow.scores))
        for position, score in enumerate(scores)
        if score is not None
    }


def _blocks(scores: Mapping[str, tuple[float, float]]) -> list[dict[str, object]]:
    blocks: dict[str, tuple[list[float | None], list[float | None]]] = {}
    for cve_id, (score, percentile) in scores.items():
        prefix, position = cve_id[:-3], int(cve_id[-3:])
        if prefix not in blocks:
            blocks[prefix] = ([None] * _BLOCK_SIZE, [None] * _BLOCK_SIZE)
        blocks[prefix][0][position] = score
        blocks[prefix][1][position] = percentile
    return [
        {"prefix": prefix, "scores": values, "percentiles": shares}
        for prefix, (values, shares) in blocks.items()
    ]
