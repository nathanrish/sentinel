"""Command line: `sentinel run` starts the worker. `sentinel --help` lists the other commands."""

import argparse
import signal
import sys
import time
from collections.abc import Callable, Sequence
from datetime import timedelta
from functools import partial
from pathlib import Path
from uuid import UUID

from apscheduler.schedulers.blocking import BlockingScheduler
from sqlalchemy import Engine

from sentinel.forecasting.service import ForecastService
from sentinel.ingestion.adapters import nvd
from sentinel.ingestion.attack_collection import AttackCollector
from sentinel.ingestion.cve_collection import CveCollector, CveListOptions
from sentinel.ingestion.epss_collection import EpssCollector, EpssOptions
from sentinel.ingestion.fetching import Fetcher, Pace, build_http_client
from sentinel.ingestion.nvd_collection import NvdCollector
from sentinel.ingestion.runs import CollectionResult
from sentinel.ingestion.service import CollectionService, kev_source
from sentinel.intelligence.overview import refresh_overview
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
    collect.add_argument("source", choices=["kev", "attack", "cve", "epss", "nvd"])
    commands.add_parser("forecast", help="score finished weeks and issue the next forecast")
    commands.add_parser("overview", help="rebuild the stored overview")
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
        if command == "overview":
            refresh_overview(build_session_factory(engine))
            return 0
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
        nvd_fetcher = Fetcher(client, pace=Pace(nvd.SECONDS_BETWEEN_REQUESTS))
        service = CollectionService(engine, fetcher, _snapshot_store(settings, engine))
        collectors: dict[str, Callable[[], CollectionResult]] = {
            "kev": partial(service.collect, kev_source(settings.kev_url)),
            "attack": AttackCollector(engine, fetcher, settings.cve_database_limit_mb).collect,
            "cve": CveCollector(engine, fetcher, _cve_options(settings)).collect,
            "epss": EpssCollector(engine, fetcher, _epss_options(settings)).collect,
            "nvd": NvdCollector(engine, nvd_fetcher, settings.cve_database_limit_mb).collect,
        }
        if source is not None:
            return _exit_code(collectors[source]())

        # The forecast must not wait for the long collections. EPSS uses dates from the CVE List.
        # The first overview counts when the host cuts off a long collection (ADR-021).
        refresh = partial(refresh_overview, build_session_factory(engine))
        steps: list[Callable[[], CollectionResult | None]] = [collectors["kev"], forecasts.update, refresh]
        if settings.attack_enabled:
            steps.append(collectors["attack"])
        if settings.cve_enabled:
            steps.append(collectors["cve"])
        if settings.epss_enabled:
            steps.append(collectors["epss"])
        steps.append(refresh)
        # The first load of NVD takes about half an hour, so it comes last.
        if settings.nvd_enabled:
            steps.append(collectors["nvd"])
        update = partial(_run_all, steps)
        if command == "run":
            _run_forever(settings, {"update": Job(update, settings.kev_interval)})
            return 0
        return update()


def _run_all(steps: Sequence[Callable[[], CollectionResult | None]]) -> int:
    """Run every step, also after one fails."""
    code, errors = 0, []
    for step in steps:
        try:
            code = max(code, _exit_code(step()))
        except Exception as error:
            errors.append(error)
    if errors:
        raise ExceptionGroup("The update did not finish", errors)
    return code


def _exit_code(result: CollectionResult | None) -> int:
    return 1 if result is CollectionResult.FAILED else 0


def _detail_window(settings: Settings) -> timedelta | None:
    return None if settings.cve_detail_days is None else timedelta(days=settings.cve_detail_days)


def _epss_options(settings: Settings) -> EpssOptions:
    return EpssOptions(
        backfill_days=settings.epss_backfill_days,
        history_window=_detail_window(settings),
        database_limit_mb=settings.cve_database_limit_mb,
    )


def _cve_options(settings: Settings) -> CveListOptions:
    return CveListOptions(
        detail_window=_detail_window(settings),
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
