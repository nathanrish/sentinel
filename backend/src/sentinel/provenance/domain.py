"""Vocabulary and rules for where facts come from."""

from datetime import datetime, timedelta
from enum import StrEnum

EVENT_SCHEMA_VERSION = "1.0"


class Classification(StrEnum):
    OBSERVED = "observed"
    SOURCE_CLAIM = "source_claim"
    ANALYST = "analyst"
    INFERRED = "inferred"


class RunStatus(StrEnum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class Freshness(StrEnum):
    FRESH = "fresh"
    STALE = "stale"
    NEVER_COLLECTED = "never_collected"


def freshness(last_success: datetime | None, stale_after: timedelta, now: datetime) -> Freshness:
    if last_success is None:
        return Freshness.NEVER_COLLECTED
    return Freshness.STALE if now - last_success > stale_after else Freshness.FRESH


class AlertCondition(StrEnum):
    NEVER_SUCCEEDED = "never_succeeded"
    STALE = "stale"
    FAILING = "failing"


def alert_condition(state: Freshness, last_run_failed: bool) -> AlertCondition | None:
    """What an operator should look into. Old data matters more than one failed run."""
    if state is Freshness.NEVER_COLLECTED:
        return AlertCondition.NEVER_SUCCEEDED
    if state is Freshness.STALE:
        return AlertCondition.STALE
    return AlertCondition.FAILING if last_run_failed else None
