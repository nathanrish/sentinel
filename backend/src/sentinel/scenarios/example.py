"""A made-up scenario that shows what the planner does. Its numbers describe no real organisation."""

from sentinel.scenarios.domain import (
    AmountRange,
    Assumption,
    Effect,
    Limits,
    Measure,
    MeasureKind,
    Scenario,
    ShareRange,
    Threat,
)

_MADE_UP = "Made up for this example."

EXAMPLE = Scenario(
    title="Example: where should next year's security budget go?",
    question="Which of three measures leaves the least expected loss for 120 thousand euros a year?",
    loss_unit="thousand euros a year",
    cost_unit="thousand euros a year",
    assumptions=(
        Assumption(
            id="losses",
            statement="Without new measures, intrusions through exposed systems cost 200 to 700 thousand "
            "euros a year, and stolen passwords 100 to 400 thousand.",
            basis=_MADE_UP,
        ),
        Assumption(
            id="patching-works",
            statement="Patching within a week prevents 40 to 75% of the loss from exposed systems.",
            basis=_MADE_UP,
        ),
        Assumption(
            id="segments-hold",
            statement="Separate network segments limit how far an intruder gets, whichever way in was used.",
            basis=_MADE_UP,
        ),
        Assumption(
            id="alerts-are-read",
            statement="Somebody reads the alerts of the monitoring and acts on the same day.",
            basis=_MADE_UP,
        ),
    ),
    threats=(
        Threat(
            id="exposed-systems",
            name="Intrusion through exposed systems",
            loss=AmountRange(low=200, likely=400, high=700),
            assumption="losses",
        ),
        Threat(
            id="stolen-passwords",
            name="Use of stolen passwords",
            loss=AmountRange(low=100, likely=250, high=400),
            assumption="losses",
        ),
    ),
    measures=(
        Measure(id="fast-patching", name="Patch within a week", kind=MeasureKind.PATCHING, cost=60),
        Measure(id="segments", name="Separate the network", kind=MeasureKind.SEGMENTATION, cost=80),
        Measure(id="monitoring", name="Monitor sign-ins and hosts", kind=MeasureKind.MONITORING, cost=50),
    ),
    effects=(
        Effect(
            measure="fast-patching",
            threat="exposed-systems",
            reduction=ShareRange(low=0.4, likely=0.6, high=0.75),
            assumption="patching-works",
        ),
        Effect(
            measure="segments",
            threat="exposed-systems",
            reduction=ShareRange(low=0.1, likely=0.35, high=0.6),
            assumption="segments-hold",
        ),
        Effect(
            measure="segments",
            threat="stolen-passwords",
            reduction=ShareRange(low=0.1, likely=0.3, high=0.6),
            assumption="segments-hold",
        ),
        Effect(
            measure="monitoring",
            threat="exposed-systems",
            reduction=ShareRange(low=0, likely=0.2, high=0.35),
            assumption="alerts-are-read",
        ),
        Effect(
            measure="monitoring",
            threat="stolen-passwords",
            reduction=ShareRange(low=0, likely=0.45, high=0.65),
            assumption="alerts-are-read",
        ),
    ),
    limits=Limits(budget=120),
)
