"""Command line: `sentinel run` starts the worker. `sentinel --help` lists the other commands."""

import argparse
import signal
import sys
import time
from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta
from functools import partial
from pathlib import Path
from uuid import UUID, uuid4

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
from sentinel.ingestion.service import (
    CollectionService,
    actors_source,
    certificates_source,
    kev_source,
    mappings_source,
)
from sentinel.intelligence.entity_resolution import refresh_affected
from sentinel.intelligence.overview import refresh_overview
from sentinel.platform.config import Settings, get_settings
from sentinel.platform.db import SessionFactory, build_engine, build_session_factory, engine_for
from sentinel.platform.logging import configure_logging, log_context
from sentinel.platform.move import move_database
from sentinel.provenance.backup import BackupService
from sentinel.provenance.backup_stores import BackupStore, DirectoryBackupStore, VercelBlobBackupStore
from sentinel.provenance.integrity import check_integrity
from sentinel.provenance.queries import list_alerts
from sentinel.provenance.snapshots import SnapshotStore, build_snapshot_store
from sentinel.worker.backtest_report import backtest_report
from sentinel.worker.new_cves import listing_forecasts
from sentinel.worker.scheduler import HEARTBEAT_INTERVAL, Job, schedule_jobs, stop

SOURCES = ["kev", "attack", "mappings", "actors", "certificates", "cve", "epss", "nvd"]


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sentinel")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("run", help="collect every source on its schedule")
    commands.add_parser("healthcheck", help="exit with 0 if the worker is alive")
    commands.add_parser("update", help="collect every source and update the forecast, once")
    collect = commands.add_parser("collect", help="collect one source now")
    collect.add_argument("source", choices=SOURCES)
    commands.add_parser("forecast", help="score finished weeks and issue the next forecast")
    commands.add_parser("overview", help="rebuild the stored overview")
    commands.add_parser("vendors", help="match the names of vendors and products again")
    commands.add_parser("alerts", help="list what is out of date or failing; exit with 1 if anything is")
    commands.add_parser("backup", help="store a copy of what cannot be collected again")
    commands.add_parser("verify", help="check that every snapshot is there and intact; exit with 1 if not")
    commands.add_parser("move-database", help="copy everything to SENTINEL_NEW_DATABASE_URL, once")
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
        with log_context(run_id=str(uuid4())):
            return _run_command(options, settings, engine)
    finally:
        engine.dispose()


def _run_command(options: argparse.Namespace, settings: Settings, engine: Engine) -> int:
    sessions = build_session_factory(engine)
    forecasts = ForecastService(sessions, settings.kev_stale_after)
    match options.command:
        case "overview":
            refresh_overview(sessions)
        case "vendors":
            refresh_affected(sessions)
        case "forecast":
            forecasts.update()
        case "correct-forecast":
            return _correct(forecasts, options.forecast_id, options.explanation)
        case "alerts":
            return _print_alerts(sessions, settings)
        case "backup":
            return _back_up(settings, engine)
        case "move-database":
            _move(settings, engine)
        case "verify":
            return _verify(sessions, build_snapshot_store(settings, build_session_factory(engine)))
        case command:
            return _collect(command, getattr(options, "source", None), settings, engine, forecasts)
    return 0


def _collect(
    command: str, source: str | None, settings: Settings, engine: Engine, forecasts: ForecastService
) -> int:
    with build_http_client() as client:
        fetcher = Fetcher(client)
        nvd_fetcher = Fetcher(client, pace=Pace(nvd.SECONDS_BETWEEN_REQUESTS))
        service = CollectionService(
            engine, fetcher, build_snapshot_store(settings, build_session_factory(engine))
        )
        collectors: dict[str, Callable[[], CollectionResult]] = {
            "kev": partial(service.collect, kev_source(settings.kev_url)),
            "attack": AttackCollector(engine, fetcher, settings.cve_database_limit_mb).collect,
            "mappings": partial(service.collect, mappings_source(settings.mappings_url)),
            "actors": partial(service.collect, actors_source(settings.actors_url)),
            "certificates": partial(service.collect, certificates_source(settings.certificates_url)),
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
        # These are due 12 hours after the end of a day, and belong in the backup.
        if settings.new_cve_forecasts_enabled:
            steps.append(listing_forecasts(build_session_factory(engine), fetcher.fetch).update)
        # Before the long collections, for the same reason.
        backup_store = _backup_store(settings)
        if backup_store is not None:
            steps.append(BackupService(engine, backup_store).run_if_due)
        enabled = {
            "attack": settings.attack_enabled,
            "mappings": settings.mappings_enabled,
            "actors": settings.actors_enabled,
            "certificates": settings.certificates_enabled,
            "cve": settings.cve_enabled,
        }
        steps += [collectors[name] for name, wanted in enabled.items() if wanted]
        # Uses the products that KEV and the CVE List name.
        steps.append(partial(refresh_affected, build_session_factory(engine)))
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


def _backup_store(settings: Settings) -> BackupStore | None:
    match settings.backup_store:
        case "none":
            return None
        case "directory":
            return DirectoryBackupStore(settings.backup_dir)
        case "vercel-blob":
            return VercelBlobBackupStore()


def _back_up(settings: Settings, engine: Engine) -> int:
    store = _backup_store(settings)
    if store is None:
        print("SENTINEL_BACKUP_STORE says that there are no backups.", file=sys.stderr)
        return 1
    print(BackupService(engine, store).run())
    return 0


def _move(settings: Settings, engine: Engine) -> None:
    if settings.new_database_url is None:
        print("There is no new database.")
        return
    old = engine_for(settings.database_url, settings)
    try:
        moved = move_database(old, engine)
    finally:
        old.dispose()
    print("Everything is in the new database." if moved else "The new database was filled before.")


def _correct(forecasts: ForecastService, forecast_id: UUID, explanation: str) -> int:
    try:
        forecasts.correct(forecast_id, explanation)
    except (LookupError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


def _print_alerts(sessions: SessionFactory, settings: Settings) -> int:
    with sessions() as session:
        alerts = list_alerts(
            session, settings.kev_stale_after, datetime.now(UTC), settings.backup_alert_after
        )
    for alert in alerts:
        last = f"{alert.last_success_at:%Y-%m-%d %H:%M} UTC" if alert.last_success_at else "never"
        print(
            f"{alert.subject}: {alert.condition}, last success: {last}. {alert.error_summary or ''}".strip()
        )
    return 1 if alerts else 0


def _verify(sessions: SessionFactory, store: SnapshotStore) -> int:
    report = check_integrity(sessions, store)
    print(f"Checked {report.snapshots} snapshots and {report.raw_records} raw records.")
    for problem in report.problems:
        print(problem)
    return 1 if report.problems else 0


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
