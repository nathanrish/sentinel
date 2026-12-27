"""Command line for research, apart from the application: `sentinel-research --help` (ADR-032)."""

import argparse
import json
import sys
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from sentinel.ingestion.adapters.kev import parse_kev, read_catalogue_file
from sentinel.ingestion.fetching import Fetcher, build_http_client
from sentinel.ingestion.new_cves import ListedInKev
from sentinel.intelligence.new_cves import DAY
from sentinel.platform.config import KEV_FEED_URL
from sentinel.research import dataset, experiment, lab
from sentinel.research.archives import Archives
from sentinel.research.hawkes_trial import run_trial
from sentinel.research.models import complete_days, export_logistic
from sentinel.research.past_warnings import past_warnings
from sentinel.research.stacking import run_stacking_trial

FIRST_DAY = date(2023, 7, 1)
_CATALOGUES = "kev-*.json"
_DAYS_PER_PART = 60


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sentinel-research")
    commands = parser.add_subparsers(dest="command", required=True)
    download = commands.add_parser("download", help="get the daily archives and the KEV catalogue")
    build = commands.add_parser("build", help="build the dataset of KEV within 30 days")
    for command in (download, build):
        command.add_argument("archives", type=Path, help="the directory of the downloaded files")
        command.add_argument("--first", type=date.fromisoformat, default=FIRST_DAY)
        command.add_argument(
            "--last", type=date.fromisoformat, required=True, help="the last publication day"
        )
    build.add_argument("dataset", type=Path, help="the file to write, compressed CSV")
    test = commands.add_parser("test", help="run the declared test and print every figure as JSON")
    test.add_argument("dataset", type=Path)
    warn = commands.add_parser("warnings", help="count the past warnings at each threshold")
    warn.add_argument("dataset", type=Path)
    export = commands.add_parser("export", help="train the logistic regression for the application")
    export.add_argument("dataset", type=Path)
    export.add_argument("version", help="a new name, such as kev-30d-logistic/2")
    trigger = commands.add_parser("hawkes", help="test whether KEV additions trigger each other")
    trigger.add_argument("catalogue", type=Path, help="the JSON file, which may be compressed with gzip")
    combine = commands.add_parser("stacking", help="test whether combined forecasts of KEV are better")
    combine.add_argument("catalogue", type=Path, help="the JSON file, which may be compressed with gzip")
    lab.add_commands(commands.add_parser("lab", help="run experiments in the sandbox and keep their records"))
    options = parser.parse_args(arguments)
    match options.command:
        case "download":
            _download(options.archives, options.first, options.last)
        case "build":
            _print(_build(options.archives, options.first, options.last, options.dataset))
        case "export":
            _print(_export(options.dataset, options.version))
        case "warnings":
            examples, sha256 = dataset.read(options.dataset)
            _print({"dataset sha256": sha256} | past_warnings(examples))
        case "lab":
            _print(lab.run_command(options))
        case "hawkes" | "stacking":
            payload, released_on = read_catalogue_file(options.catalogue)
            trial = run_trial if options.command == "hawkes" else run_stacking_trial
            _print(trial([record.value.date_added for record in payload.records], released_on))
        case _:
            _print(_test(options.dataset))
    return 0


def _print(result: Any) -> None:
    json.dump(result, sys.stdout, indent=2)
    print()


def _download(directory: Path, first: date, last: date) -> None:
    with build_http_client() as client:
        fetcher = Fetcher(client)
        # The forecast for a day also needs the files of the next.
        missing = Archives(directory).download(first, last + DAY, fetcher.fetch)
        # Outcomes are certain up to the day of the download, also if CISA added nothing for days.
        today = datetime.now(UTC).date()
        (directory / _CATALOGUES.replace("*", str(today))).write_bytes(fetcher.fetch(KEV_FEED_URL))
    for url in missing:
        print(f"There is no {url}", file=sys.stderr)


def _build(directory: Path, first: date, last: date, target: Path) -> dict[str, Any]:
    catalogue = max(directory.glob(_CATALOGUES))
    known_until = date.fromisoformat(catalogue.stem.removeprefix("kev-"))
    payload = parse_kev(catalogue.read_bytes())
    entries = [record.value for record in payload.records]
    kev = [ListedInKev(entry.cve_id, entry.vendor, entry.date_added) for entry in entries]
    starts = [first + number * DAY for number in range(0, (last - first).days + 1, _DAYS_PER_PART)]
    ends = [min(start + timedelta(days=_DAYS_PER_PART - 1), last) for start in starts]
    with ProcessPoolExecutor() as pool:
        futures = [
            pool.submit(_build_part, directory, kev, known_until, start, end)
            for start, end in zip(starts, ends, strict=True)
        ]
        parts = [future.result() for future in futures]
    examples = [example for part in parts for example in part.examples]
    left_out: Counter[str] = Counter()
    for part in parts:
        left_out.update(part.left_out)
    return {
        "sha256": dataset.write(examples, target),
        "KEV catalogue": payload.version,
        "outcomes known until": str(known_until),
        "published": [str(first), str(last)],
        "examples": dict(Counter(example.outcome.value for example in examples)),
        "without an EPSS score": sum(example.epss is None for example in examples),
        "left out": dict(left_out),
    }


def _build_part(
    directory: Path, kev: Sequence[ListedInKev], known_until: date, first: date, last: date
) -> dataset.Dataset:
    return dataset.build(Archives(directory), kev, known_until, first, last)


def _test(path: Path) -> dict[str, Any]:
    examples, sha256 = dataset.read(path)
    result = experiment.report(experiment.run(examples))
    return {
        "dataset sha256": sha256,
        "seed": experiment.SEED,
        "wins": {name: experiment.wins(result, name) for name in experiment.MODELS},
        "results": result,
    }


def _export(path: Path, version: str) -> dict[str, Any]:
    examples, sha256 = dataset.read(path)
    return asdict(export_logistic(complete_days(examples), version, sha256))


if __name__ == "__main__":
    sys.exit(main())
