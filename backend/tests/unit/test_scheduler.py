import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from apscheduler.schedulers.background import BackgroundScheduler

from sentinel.worker.scheduler import Job, schedule_jobs, stop


@pytest.mark.case("S1-08.1")
def test_each_job_is_scheduled_at_its_interval_and_due_at_once(tmp_path: Path) -> None:
    scheduler = BackgroundScheduler(timezone="UTC")
    schedule_jobs(scheduler, {"collect-kev": Job(lambda: None, timedelta(hours=6))}, tmp_path / "beat")

    job = next(job for job in scheduler.get_jobs() if job.id == "collect-kev")
    assert job.trigger.interval == timedelta(hours=6)
    assert job.next_run_time <= datetime.now(UTC)


@pytest.mark.case("S1-08.2")
def test_failing_job_is_logged_and_does_not_stop_the_worker(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    def fail() -> None:
        raise RuntimeError("broken")

    scheduler = BackgroundScheduler(timezone="UTC")
    schedule_jobs(scheduler, {"collect-kev": Job(fail, timedelta(hours=6))}, tmp_path / "beat")
    with caplog.at_level(logging.ERROR):
        for job in scheduler.get_jobs():
            job.func()

    assert "scheduled job failed" in caplog.text
    assert (tmp_path / "beat").exists()


def test_a_repeated_stop_signal_is_harmless() -> None:
    scheduler = BackgroundScheduler(timezone="UTC")
    scheduler.start()
    stop(scheduler)
    stop(scheduler)
    assert not scheduler.running
