"""Runs collectors on a schedule."""

import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from apscheduler.schedulers.base import BaseScheduler

from sentinel.platform.logging import log_context

logger = logging.getLogger(__name__)

HEARTBEAT_INTERVAL = timedelta(seconds=30)


@dataclass(frozen=True, slots=True)
class Job:
    run: Callable[[], object]
    interval: timedelta


def _guarded(name: str, run: Callable[[], object]) -> Callable[[], None]:
    def guarded() -> None:
        with log_context(run_id=str(uuid4())):
            try:
                run()
            except Exception:
                logger.exception("scheduled job failed", extra={"job": name})

    return guarded


def schedule_jobs(scheduler: BaseScheduler, jobs: Mapping[str, Job], heartbeat_file: Path) -> None:
    """Schedule each job at its interval, starting now, and a heartbeat for health checks."""

    def beat() -> None:
        heartbeat_file.parent.mkdir(parents=True, exist_ok=True)
        heartbeat_file.touch()

    all_jobs = {"heartbeat": Job(beat, HEARTBEAT_INTERVAL)} | dict(jobs)
    for name, job in all_jobs.items():
        scheduler.add_job(
            _guarded(name, job.run),
            "interval",
            id=name,
            seconds=job.interval.total_seconds(),
            next_run_time=datetime.now(UTC),
            coalesce=True,
            max_instances=1,
            misfire_grace_time=None,
        )


def stop(scheduler: BaseScheduler) -> None:
    """Stop without waiting for jobs. A repeated signal, as from Ctrl+C under `uv run`, changes nothing."""
    if scheduler.running:
        scheduler.shutdown(wait=False)
