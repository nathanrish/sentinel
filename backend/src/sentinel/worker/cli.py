"""Command line: `sentinel run` starts the worker. `sentinel --help` lists the other commands."""

import argparse
import signal
import sys
import time
from collections.abc import Sequence
from datetime import timedelta
from functools import partial
from pathlib import Path
from uuid import UUID

from apscheduler.schedulers.blocking import BlockingScheduler
from sqlalchemy import Engine

from sentinel.forecasting.service import ForecastService
from sentinel.ingestion.cve_collection import CveCollector, CveListOptions
from sentinel.ingestion.fetching import Fetcher, build_http_client
from sentinel.ingestion.runs import CollectionResult
from sentinel.ingestion.service import CollectionService, kev_source
from sentinel.platform.config import Settings, get_settings
from sentinel.platform.db import build_engine, build_session_factory
from sentinel.platform.logging import configure_logging
from sentinel.provenance.snapshots import DatabaseSnapshotStore, FileSnapshotStore, SnapshotStore
from sentinel.worker.backtest_report import backtest_report
from sentinel.worker.scheduler import HEARTBEAT_INTERVAL, Job, schedule_jobs, stop


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sentinel")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("run", help="collect every source on its schedule")
    commands.add_parser("healthcheck", help="exit with 0 if the worker is alive")
    commands.add_parser("update", help="collect every source and update the forecast, once")
    collect = commands.add_parser("collect", help="collect one source now")
    collect.add_argument("source", choices=["kev", "cve"])
    commands.add_parser("forecast", help="score finished weeks and issue the next forecast")
    correct = commands.add_parser("correct-forecast", help="attach a correction to an issued forecast")
    correct.add_argument("forecast_id", type=UUID)
    correct.add_argument("explanation")
    test = commands.add_parser("backtest", help="test the forecast model on a KEV catalogue file")
    test.add_argument("catalogue", type=Path, help="the JSON file, which may be compressed with gzip")
    options = parser.parse_args(arguments)
    command = options.command
    if command == "backtest":
        print(backtest_report(options.catalogue))
        return 0

    settings = get_settings()
    configure_logging(settings.log_level)
    if command == "healthcheck":
        return _healthcheck(settings)

    engine = build_engine(settings)
    try:
        forecasts = ForecastService(build_session_factory(engine), settings.kev_stale_after)
        if command == "forecast":
            forecasts.update()
            return 0
        if command == "correct-forecast":
            return _correct(forecasts, options.forecast_id, options.explanation)
        return _collect(command, getattr(options, "source", None), settings, engine, forecasts)
    finally:
        engine.dispose()


def _collect(
    command: str, source: str | None, settings: Settings, engine: Engine, forecasts: ForecastService
) -> int:
    with build_http_client() as client:
        fetcher = Fetcher(client)
        service = CollectionService(engine, fetcher, _snapshot_store(settings, engine))
        collect_kev = partial(service.collect, kev_source(settings.kev_url))
        collect_cve = CveCollector(engine, fetcher, _cve_options(settings)).collect
        if source is not None:
            return _exit_code(collect_kev() if source == "kev" else collect_cve())

        def update_everything() -> int:
            """Collect KEV, forecast, then collect the CVE List. A failure does not stop the later steps."""
            try:
                kev = collect_kev()
            finally:
                try:
                    forecasts.update()
                finally:
                    # Last, because it is the longest and the forecast must not wait for it.
                    cve = collect_cve() if settings.cve_enabled else CollectionResult.SKIPPED
            return max(_exit_code(kev), _exit_code(cve))

        if command == "run":
            _run_forever(settings, {"update": Job(update_everything, settings.kev_interval)})
            return 0
        return update_everything()


def _exit_code(result: CollectionResult) -> int:
    return 1 if result is CollectionResult.FAILED else 0


def _cve_options(settings: Settings) -> CveListOptions:
    days = settings.cve_detail_days
    return CveListOptions(
        detail_window=None if days is None else timedelta(days=days),
        database_limit_mb=settings.cve_database_limit_mb,
    )


def _snapshot_store(settings: Settings, engine: Engine) -> SnapshotStore:
    if settings.snapshot_store == "database":
        return DatabaseSnapshotStore(build_session_factory(engine))
    return FileSnapshotStore(settings.snapshot_dir)


def _correct(forecasts: ForecastService, forecast_id: UUID, explanation: str) -> int:
    try:
        forecasts.correct(forecast_id, explanation)
    except (LookupError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


def _run_forever(settings: Settings, jobs: dict[str, Job]) -> None:
    scheduler = BlockingScheduler(timezone="UTC")
    schedule_jobs(scheduler, jobs, settings.heartbeat_file)
    for signal_number in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signal_number, lambda *_: stop(scheduler))
    scheduler.start()


def _healthcheck(settings: Settings) -> int:
    try:
        age = time.time() - settings.heartbeat_file.stat().st_mtime
    except FileNotFoundError:
        return 1
    return 0 if age < 3 * HEARTBEAT_INTERVAL.total_seconds() else 1
