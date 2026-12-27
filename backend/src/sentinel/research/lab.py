"""Real questions for the research lab, and its command line (ADR-040)."""

import argparse
import json
import uuid
from collections.abc import Sequence
from dataclasses import asdict
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from sentinel.forecasting.listing import Outcome, outcome_known_on
from sentinel.intelligence.new_cves import DAY
from sentinel.lab.domain import Author, AuthorKind, Case, Challenge, Protocol
from sentinel.lab.experiments import Candidate, Experiment, Laboratory, list_all
from sentinel.lab.sandbox import Sandbox
from sentinel.platform.config import Settings
from sentinel.platform.db import build_engine, build_session_factory
from sentinel.research import dataset
from sentinel.research.dataset import Example

# Built by `make lab-image`.
IMAGE = "sentinel-lab"
_NO_INPUTS = {"cve_id", "published_on", "outcome"}


def kev_challenge(examples: Sequence[Example], first: date, last: date) -> Challenge:
    """Which CVEs published on these days enter KEV within 30 days. Candidates learn anew each month."""
    if any(item.outcome is Outcome.PENDING and item.published_on <= last for item in examples):
        raise ValueError("some outcomes of the test period are not known yet")
    months = {(item.published_on.year, item.published_on.month) for item in examples}
    starts = sorted({first, *(day for month in months if first < (day := date(*month, 1)) <= last)})
    return Challenge(
        "kev-30-days",
        tuple(_case(item) for item in examples if item.published_on <= last),
        # The forecast for the first CVEs of a month is made on its second day.
        refits=tuple(day + DAY for day in starts),
        last_day=last + DAY,
    )


def _case(example: Example) -> Case:
    # The forecast is made at the end of the day after publication.
    day = example.published_on + DAY
    inputs = {
        name: "" if value is None else str(value)
        for name, value in asdict(example).items()
        if name not in _NO_INPUTS
    }
    return Case(
        id=example.cve_id,
        cutoff=day,
        inputs=inputs,
        known_on=dict.fromkeys(inputs, day),
        outcome=example.outcome is Outcome.LISTED,
        outcome_known_on=outcome_known_on(example.published_on),
    )


def add_commands(parser: argparse.ArgumentParser) -> None:
    commands = parser.add_subparsers(dest="lab_command", required=True)
    submit = commands.add_parser("submit", help="declare and run an experiment")
    submit.add_argument("program", type=Path, help="a Python file that runs alone")
    submit.add_argument("protocol", type=Path, help="the declaration, as JSON")
    submit.add_argument("--author", required=True)
    repeat = commands.add_parser("repeat", help="run an experiment again and compare")
    repeat.add_argument("experiment", type=uuid.UUID)
    for command in (submit, repeat):
        command.add_argument("dataset", type=Path, help="as written by `sentinel-research build`")
        command.add_argument("--first", type=date.fromisoformat, required=True, help="the first test day")
        command.add_argument("--last", type=date.fromisoformat, required=True, help="the last test day")
        command.add_argument("--runtime", help="a stronger container runtime, such as runsc")
    commands.add_parser("list", help="show every experiment, also the rejected ones")


def run_command(options: argparse.Namespace, settings: Settings | None = None) -> Any:
    engine = build_engine(settings or Settings())
    sessions = build_session_factory(engine)
    try:
        if options.lab_command == "list":
            with sessions() as session:
                return [_shown(item) for item in list_all(session)]
        examples, _ = dataset.read(options.dataset)
        challenge = kev_challenge(examples, options.first, options.last)
        laboratory = Laboratory(sessions, Sandbox(IMAGE, options.runtime))
        now = datetime.now(UTC)
        if options.lab_command == "repeat":
            return _shown(laboratory.repeat(options.experiment, challenge, now))
        candidate = Candidate(
            Author(name=options.author, kind=AuthorKind.PERSON),
            Protocol.model_validate_json(options.protocol.read_bytes()),
            options.program.read_text(encoding="utf-8"),
        )
        return _shown(laboratory.submit(candidate, challenge, now))
    finally:
        engine.dispose()


def _shown(experiment: Experiment) -> dict[str, Any]:
    """Everything but the program, which is long."""
    shown = asdict(experiment) | {
        "author": experiment.author.model_dump(mode="json"),
        "protocol": experiment.protocol.model_dump(mode="json"),
    }
    del shown["program"]
    found: dict[str, Any] = json.loads(json.dumps(shown, default=str))
    return found
