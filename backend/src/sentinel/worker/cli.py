"""Command line: `sentinel run` starts the worker, `sentinel collect <source>` collects once."""

import argparse
import signal
import time
from collections.abc import Sequence
from functools import partial

from apscheduler.schedulers.blocking import BlockingScheduler

from sentinel.ingestion.fetching import Fetcher, build_http_client
from sentinel.ingestion.service import CollectionResult, CollectionService, kev_source
from sentinel.platform.config import Settings, get_settings
from sentinel.platform.db import build_engine
from sentinel.platform.logging import configure_logging
from sentinel.provenance.snapshots import FileSnapshotStore
from sentinel.worker.scheduler import HEARTBEAT_INTERVAL, Job, schedule_jobs


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sentinel")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("run", help="collect every source on its schedule")
    commands.add_parser("healthcheck", help="exit with 0 if the worker is alive")
    collect = commands.add_parser("collect", help="collect one source now")
    collect.add_argument("source", choices=["kev"])
    command = parser.parse_args(arguments).command

    settings = get_settings()
    configure_logging(settings.log_level)
    if command == "healthcheck":
        return _healthcheck(settings)

    engine = build_engine(settings)
    try:
        with build_http_client() as client:
            service = CollectionService(engine, Fetcher(client), FileSnapshotStore(settings.snapshot_dir))
            collect_kev = partial(service.collect, kev_source(settings.kev_url))
            if command == "collect":
                return 1 if collect_kev() is CollectionResult.FAILED else 0
            _run_forever(settings, {"collect-kev": Job(collect_kev, settings.kev_interval)})
            return 0
    finally:
        engine.dispose()


def _run_forever(settings: Settings, jobs: dict[str, Job]) -> None:
    scheduler = BlockingScheduler(timezone="UTC")
    schedule_jobs(scheduler, jobs, settings.heartbeat_file)
    for signal_number in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signal_number, lambda *_: scheduler.shutdown(wait=False))
    scheduler.start()


def _healthcheck(settings: Settings) -> int:
    try:
        age = time.time() - settings.heartbeat_file.stat().st_mtime
    except FileNotFoundError:
        return 1
    return 0 if age < 3 * HEARTBEAT_INTERVAL.total_seconds() else 1
