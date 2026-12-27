"""Judges a candidate from outside of its sandbox. The program never gets the outcomes (ADR-040)."""

import csv
import io
import math
import os
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from enum import StrEnum
from random import Random
from typing import Protocol as Interface

from sentinel.lab.domain import (
    ROW,
    BaseRate,
    Case,
    Challenge,
    ChallengeError,
    LeakageError,
    Metric,
    Protocol,
    Round,
)
from sentinel.lab.sandbox import Ending, Limits, Run

LIMITS = Limits(seconds=600, memory_mb=2048, output_kb=16 * 1024)
# Containers at the same time. Each may use one core.
_PARALLEL = min(4, os.cpu_count() or 1)
_SAMPLES = 10_000
# A forecast of exactly 0 or 1 that fails would cost infinitely much.
_SMALLEST = 1e-6
_PROBABILITY = "probability"
_SHOWN_ERRORS = 2000


class Verdict(StrEnum):
    ACCEPTED = "accepted"
    # The gain over the baseline is too small or too uncertain.
    NOT_BETTER = "not_better"
    LEAKAGE = "leakage"
    # The program failed, broke a limit or gave no usable answer.
    BROKEN = "broken"


@dataclass(frozen=True, slots=True)
class Evaluation:
    verdict: Verdict
    reason: str
    # Empty unless the candidate answered.
    metrics: Mapping[str, float]
    # One for each refit. Empty if the candidate was refused before it ran.
    runs: tuple[Run, ...]


class Runner(Interface):
    def run(
        self, program: str, files: Mapping[str, bytes] | None = None, limits: Limits | None = None
    ) -> Run: ...


class _AnswerError(ValueError):
    pass


def evaluate(
    runner: Runner, program: str, challenge: Challenge, protocol: Protocol, attempt: int = 1
) -> Evaluation:
    """Run the candidate and compare it with the baseline.

    `attempt` counts the experiments on the same outcomes. The more there are, the wider the interval.
    """
    try:
        challenge.refuse_leakage()
    except LeakageError as error:
        return Evaluation(Verdict.LEAKAGE, str(error), {}, ())
    rounds = challenge.rounds()
    # The first alone, because a broken program fails there already.
    first = _forecast(runner, program, rounds[0], protocol.seed)
    if isinstance(first, Evaluation):
        return first
    with ThreadPoolExecutor(_PARALLEL) as pool:
        others = pool.map(lambda item: _forecast(runner, program, item, protocol.seed), rounds[1:])
        found = [first]
        for other in others:
            if isinstance(other, Evaluation):
                return other
            found.append(other)
    runs = tuple(item.run for item in found)
    baseline = [
        value
        for item, given in zip(found, rounds, strict=True)
        for value in baseline_forecasts(given, protocol, item.cases)
    ]
    metrics = _compare(
        [case for item in found for case in item.cases],
        [value for item in found for value in item.values],
        baseline,
        protocol,
        attempt,
    )
    if metrics["gain_lower"] > protocol.failure_criterion.minimum_gain:
        reason = "The whole interval of the gain lies above the minimum."
        return Evaluation(Verdict.ACCEPTED, reason, metrics, runs)
    reason = "The interval of the gain reaches down to the minimum or below."
    return Evaluation(Verdict.NOT_BETTER, reason, metrics, runs)


@dataclass(frozen=True, slots=True)
class _Forecasts:
    run: Run
    cases: tuple[Case, ...]
    values: list[float]


def _forecast(runner: Runner, program: str, given: Round, seed: int) -> _Forecasts | Evaluation:
    """The forecasts of one round, or the verdict if there are none."""
    files, cases = given.files(seed)
    run = runner.run(program, files, LIMITS)
    if run.ending is not Ending.FINISHED:
        return Evaluation(Verdict.BROKEN, f"{run.ending}: {run.errors[-_SHOWN_ERRORS:]}", {}, (run,))
    try:
        return _Forecasts(run, cases, _answer(run.output, len(cases)))
    except _AnswerError as error:
        return Evaluation(Verdict.BROKEN, str(error), {}, (run,))


def baseline_forecasts(given: Round, protocol: Protocol, cases: Sequence[Case]) -> list[float]:
    """What the baseline says about these cases."""
    declared = protocol.baseline
    if isinstance(declared, BaseRate):
        rate = sum(case.outcome for case in given.train) / len(given.train)
        return [rate] * len(cases)
    if declared.name not in cases[0].inputs:
        raise ChallengeError(f"the baseline {declared.name} is not among the inputs")
    try:
        return [_probability(case.inputs[declared.name]) for case in cases]
    except _AnswerError as error:
        raise ChallengeError(f"the baseline {declared.name} is no forecast: {error}") from error


def _answer(output: str, expected: int) -> list[float]:
    """The forecasts by row. Every row must be there exactly once."""
    reader = csv.DictReader(io.StringIO(output))
    if reader.fieldnames != [ROW, _PROBABILITY]:
        raise _AnswerError(f"The program must print a table with the columns {ROW} and {_PROBABILITY}.")
    found: dict[str, float] = {}
    for line in reader:
        if line[ROW] in found:
            raise _AnswerError(f"Row {line[ROW]} was answered twice.")
        found[line[ROW]] = _probability(line[_PROBABILITY])
    rows = [str(row) for row in range(expected)]
    if found.keys() != set(rows):
        raise _AnswerError("The rows of the answer are not those of the test cases.")
    return [found[row] for row in rows]


def _probability(text: str | None) -> float:
    try:
        value = float(text or "")
    except ValueError:
        value = math.nan
    if not 0 <= value <= 1:
        raise _AnswerError(f"{text!r} is not a probability.")
    return value


def _compare(
    cases: Sequence[Case],
    forecasts: Sequence[float],
    baseline: Sequence[float],
    protocol: Protocol,
    attempt: int,
) -> dict[str, float]:
    loss = _LOSSES[protocol.metric]
    candidate = [loss(value, case.outcome) for value, case in zip(forecasts, cases, strict=True)]
    reference = [loss(value, case.outcome) for value, case in zip(baseline, cases, strict=True)]
    gains = [before - after for before, after in zip(reference, candidate, strict=True)]
    # Bonferroni: of all attempts together, at most the declared share wins by luck.
    chance = (1 - protocol.failure_criterion.confidence) / attempt
    lower, upper = _interval(cases, gains, chance, protocol.seed)
    return {
        "candidate": math.fsum(candidate) / len(cases),
        "baseline": math.fsum(reference) / len(cases),
        "gain": math.fsum(gains) / len(cases),
        "gain_lower": lower,
        "gain_upper": upper,
    }


def _interval(cases: Sequence[Case], gains: Sequence[float], chance: float, seed: int) -> tuple[float, float]:
    """A bootstrap over whole weeks, because cases of the same week share causes."""
    weeks: dict[tuple[int, int], tuple[float, int]] = {}
    for case, gain in zip(cases, gains, strict=True):
        total, count = weeks.get(case.week, (0.0, 0))
        weeks[case.week] = total + gain, count + 1
    # In the order of time, so that the order of the rows does not matter.
    groups = [weeks[week] for week in sorted(weeks)]
    random = Random(seed)  # noqa: S311 - repeatable on purpose
    means = []
    for _ in range(_SAMPLES):
        sample = random.choices(groups, k=len(groups))
        means.append(sum(total for total, _ in sample) / sum(count for _, count in sample))
    means.sort()
    # Rounded outwards.
    cut = math.floor(chance / 2 * _SAMPLES)
    return means[cut], means[-1 - cut]


def _log_loss(forecast: float, outcome: bool) -> float:
    likelihood = forecast if outcome else 1 - forecast
    return -math.log(max(likelihood, _SMALLEST))


def _brier(forecast: float, outcome: bool) -> float:
    return (forecast - outcome) ** 2


_LOSSES: Mapping[Metric, Callable[[float, bool], float]] = {Metric.LOG_LOSS: _log_loss, Metric.BRIER: _brier}
