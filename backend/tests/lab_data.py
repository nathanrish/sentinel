"""A small forecasting problem with a known answer: the outcome follows with the probability `signal`."""

from collections.abc import Callable
from datetime import date, timedelta
from random import Random
from typing import Any

from sentinel.lab.domain import Case, Challenge, Protocol

FIRST_TEST_DAY = date(2026, 1, 5)
TEST_DAYS = 7 * 20
SECOND_REFIT = date(2026, 3, 30)
LAST_TEST_DAY = FIRST_TEST_DAY + timedelta(days=TEST_DAYS - 1)
PER_DAY = 5


def protocol(**changes: Any) -> dict[str, Any]:
    return {
        "question": "Does the signal help?",
        "metric": "log_loss",
        "baseline": {"kind": "base_rate"},
        "failure_criterion": {"minimum_gain": 0, "confidence": 0.95},
        "tolerance": 0,
        "seed": 1,
    } | changes


PROTOCOL = Protocol.model_validate(protocol())


def cases(
    first: date, days: int, seed: int, change: Callable[[dict[str, Any]], None] | None = None
) -> tuple[Case, ...]:
    random = Random(seed)  # noqa: S311
    found = []
    for number in range(days * PER_DAY):
        cutoff = first + timedelta(days=number // PER_DAY)
        signal = random.choice((0.1, 0.8))
        given: dict[str, Any] = {
            "id": f"CVE-{first.year}-{number:05}",
            "cutoff": cutoff,
            "inputs": {"signal": str(signal), "noise": str(random.random())},
            "known_on": {"signal": cutoff, "noise": cutoff - timedelta(days=1)},
            "outcome": random.random() < signal,
            "outcome_known_on": cutoff + timedelta(days=30),
        }
        if change:
            change(given)
        found.append(Case(**given))
    return tuple(found)


def challenge(change: Callable[[dict[str, Any]], None] | None = None) -> Challenge:
    return Challenge(
        name="signal/1",
        cases=(
            *cases(date(2025, 1, 6), 60, seed=1, change=change),
            *cases(FIRST_TEST_DAY, TEST_DAYS, seed=2, change=change),
        ),
        refits=(FIRST_TEST_DAY, SECOND_REFIT),
        last_day=LAST_TEST_DAY,
    )


# Learns how often the outcome follows each value of an input.
PROGRAM = """
import csv
from collections import defaultdict

seen = defaultdict(list)
for row in csv.DictReader(open("train.csv")):
    seen[row["{input}"]].append(int(row["outcome"]))
print("row,probability")
for row in csv.DictReader(open("test.csv")):
    outcomes = seen.get(row["{input}"], [0, 1])
    print(row["row"], sum(outcomes) / len(outcomes), sep=",")
"""
GOOD = PROGRAM.replace("{input}", "signal")
WEAK = PROGRAM.replace("{input}", "noise")
