from itertools import chain, combinations
from random import Random
from typing import Any

import pytest
from pydantic import ValidationError

from sentinel.scenarios.domain import MAX_ASSUMPTIONS, MAX_MEASURES, MAX_THREATS, Scenario
from sentinel.scenarios.example import EXAMPLE
from sentinel.scenarios.planner import End, Limit, LimitKind, solve


def spread(low: float, likely: float, high: float) -> dict[str, float]:
    return {"low": low, "likely": likely, "high": high}


def scenario(**changes: Any) -> Scenario:
    """One threat of 100. Alone, a leaves 50 for 10, b 60 for 8, and c 80 for 2."""
    effects = {"a": spread(0.1, 0.5, 0.6), "b": spread(0.4, 0.4, 0.4), "c": spread(0.2, 0.2, 0.2)}
    content = {
        "title": "Test",
        "question": "Which?",
        "loss_unit": "EUR",
        "cost_unit": "EUR",
        "assumptions": [{"id": name, "statement": "It works.", "basis": "Test."} for name in ("t", *effects)],
        "threats": [{"id": "x", "name": "X", "loss": spread(50, 100, 200), "assumption": "t"}],
        "measures": [
            {"id": name, "name": name, "kind": "other", "cost": cost}
            for name, cost in (("a", 10), ("b", 8), ("c", 2))
        ],
        "effects": [
            {"measure": name, "threat": "x", "reduction": reduction, "assumption": name}
            for name, reduction in effects.items()
        ],
    }
    return Scenario.model_validate(content | changes)


def needing(share: float) -> dict[str, Any]:
    loss = spread(50, 100, 200)
    return {"threats": [{"id": "x", "name": "X", "loss": loss, "assumption": "t", "least_reduction": share}]}


@pytest.mark.case("C3-01.1")
@pytest.mark.parametrize(
    ("limits", "measures", "cost", "loss"),
    [
        ({}, ("a", "b", "c"), 20, 24),
        # The two best ones do not fit together, and a with c beats b with c.
        ({"budget": 12}, ("a", "c"), 12, 40),
        ({"budget": 10}, ("b", "c"), 10, 48),
        ({"budget": 0}, (), 0, 100),
        ({"budget": 12, "required": ["b"]}, ("b", "c"), 10, 48),
        ({"exclusive": [["a", "b"], ["a", "c"]]}, ("b", "c"), 10, 48),
    ],
)
def test_the_known_best_answer(
    limits: dict[str, Any], measures: tuple[str, ...], cost: float, loss: float
) -> None:
    best = solve(scenario(limits=limits)).best
    assert best is not None
    assert (best.measures, best.cost) == (measures, cost)
    assert best.loss == pytest.approx(loss)
    assert best.loss_by_threat == {"x": best.loss}


@pytest.mark.case("C3-01.1")
def test_among_equal_answers_the_cheapest_wins() -> None:
    same = spread(0.5, 0.5, 0.5)
    effects = [{"measure": name, "threat": "x", "reduction": same, "assumption": "a"} for name in ("a", "b")]
    found = solve(
        scenario(
            effects=effects,
            assumptions=[{"id": name, "statement": "S", "basis": "B"} for name in ("t", "a")],
            limits={"exclusive": [["a", "b"]]},
        )
    )
    # c does nothing here, so it is not bought.
    assert found.best is not None
    assert found.best.measures == ("b",)


@pytest.mark.case("C3-01.1")
def test_each_measure_alone_is_listed_for_comparison() -> None:
    found = solve(scenario(limits={"budget": 1}))
    assert found.without_measures.loss == 100
    assert [(plan.measures, plan.loss) for plan in found.alone] == [(("a",), 50), (("b",), 60), (("c",), 80)]


def random_scenario(random: Random) -> Scenario:
    names, threats = [f"m{i}" for i in range(5)], [f"t{i}" for i in range(3)]
    return Scenario.model_validate(
        {
            "title": "Random",
            "question": "Which?",
            "loss_unit": "EUR",
            "cost_unit": "EUR",
            "assumptions": [{"id": "all", "statement": "S", "basis": "B"}],
            "threats": [
                {"id": name, "name": name, "loss": spread(0, random.uniform(1, 99), 99), "assumption": "all"}
                for name in threats
            ],
            "measures": [
                {"id": name, "name": name, "kind": "other", "cost": random.randint(1, 9)} for name in names
            ],
            "effects": [
                {"measure": m, "threat": t, "reduction": spread(0, random.random(), 1), "assumption": "all"}
                for m in names
                for t in threats
            ],
            "limits": {"budget": random.randint(3, 25)},
        }
    )


@pytest.mark.case("C3-01.1")
def test_no_combination_beats_the_answer() -> None:
    random = Random(7)  # noqa: S311 - test data
    for _ in range(50):
        given = random_scenario(random)
        cost = {measure.id: measure.cost for measure in given.measures}
        left = {(effect.measure, effect.threat): 1 - effect.reduction.likely for effect in given.effects}

        def loss(chosen: tuple[str, ...], given: Scenario = given, left: Any = left) -> float:
            total = 0.0
            for threat in given.threats:
                remaining = threat.loss.likely
                for name in chosen:
                    remaining *= left[name, threat.id]
                total += remaining
            return total

        choices = chain.from_iterable(combinations(cost, size) for size in range(len(cost) + 1))
        budget = given.limits.budget or 0
        least = min(loss(chosen) for chosen in choices if sum(cost[name] for name in chosen) <= budget)
        best = solve(given).best
        assert best is not None
        assert best.cost <= budget
        assert best.loss == pytest.approx(least)


BUDGET = Limit(LimitKind.BUDGET)


@pytest.mark.case("C3-01.2")
@pytest.mark.parametrize(
    ("limits", "share", "conflict"),
    [
        ({"budget": 9, "required": ["c", "a"]}, 0, {BUDGET, Limit(LimitKind.REQUIRED, ("a",))}),
        (
            {"budget": 99, "required": ["a", "b"], "exclusive": [["a", "b"]]},
            0,
            {
                Limit(LimitKind.REQUIRED, ("a",)),
                Limit(LimitKind.REQUIRED, ("b",)),
                Limit(LimitKind.EXCLUSIVE, ("a", "b")),
            },
        ),
        ({"budget": 12}, 0.7, {BUDGET, Limit(LimitKind.LEAST_REDUCTION, ("x",))}),
        ({}, 0.9, {Limit(LimitKind.LEAST_REDUCTION, ("x",))}),
    ],
)
def test_limits_that_clash_are_named(limits: dict[str, Any], share: float, conflict: set[Limit]) -> None:
    found = solve(scenario(limits=limits, **needing(share)))
    assert found.best is None
    assert found.shifts == ()
    assert set(found.conflict) == conflict


@pytest.mark.case("C3-01.2")
def test_a_limit_that_is_met_exactly_is_met() -> None:
    # 0.1 + 0.2 is a little more than 0.3 for a computer, and 1 - 0.5 * 0.6 a little less than 0.7.
    measures = [
        {"id": n, "name": n, "kind": "other", "cost": c} for n, c in (("a", 0.1), ("b", 0.2), ("c", 9))
    ]
    found = solve(scenario(measures=measures, limits={"budget": 0.3}, **needing(0.7)))
    assert found.best is not None
    assert found.best.measures == ("a", "b")


@pytest.mark.case("C3-01.4")
def test_each_assumption_is_tried_at_both_ends() -> None:
    found = solve(scenario(limits={"budget": 12}))
    shifts = {(shift.assumption, shift.end): shift for shift in found.shifts}
    assert set(shifts) == {(name, end) for name in "tabc" for end in (End.LOW, End.HIGH)}

    weak = shifts["a", End.LOW]
    assert weak.best is not None
    assert (weak.kept.measures, weak.best.measures) == (("a", "c"), ("b", "c"))
    assert (weak.kept.loss, weak.best.loss) == (pytest.approx(72), pytest.approx(48))
    assert weak.regret == pytest.approx(24)

    # A higher loss changes the amount, but not the choice.
    loss = shifts["t", End.HIGH]
    assert (loss.kept.loss, loss.regret) == (pytest.approx(80), 0)


@pytest.mark.case("C3-01.4")
def test_a_plan_that_no_longer_meets_a_limit_is_reported() -> None:
    limit = Limit(LimitKind.LEAST_REDUCTION, ("x",))
    found = solve(scenario(limits={"budget": 12}, **needing(0.5)))
    weak = next(shift for shift in found.shifts if (shift.assumption, shift.end) == ("a", End.LOW))
    assert weak.kept_breaks == (limit,)
    assert weak.regret is None
    assert weak.best is not None
    assert weak.best.measures == ("b", "c")

    found = solve(scenario(limits={"budget": 12}, **needing(0.55)))
    weak = next(shift for shift in found.shifts if (shift.assumption, shift.end) == ("a", End.LOW))
    assert (weak.best, weak.regret) == (None, None)


@pytest.mark.case("C3-01.4")
def test_the_example_shows_a_choice_that_depends_on_an_assumption() -> None:
    found = solve(EXAMPLE)
    assert found.best is not None
    assert found.best.measures == ("fast-patching", "monitoring")
    changed = {
        (shift.assumption, shift.end)
        for shift in found.shifts
        if shift.best and shift.best.measures != found.best.measures
    }
    assert changed


@pytest.mark.case("C1-01.1")
@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ({"effects": []}, "causal graph"),
        ({"assumptions": []}, "stated assumptions"),
        ({"limits": {"required": ["z"]}}, "no measure z"),
        ({"limits": {"exclusive": [["a", "z"]]}}, "no measure z"),
        (
            {"threats": [{"id": "x", "name": "X", "loss": spread(1, 2, 3), "assumption": "z"}]},
            "no assumption z",
        ),
        ({"threats": [{"id": "y", "name": "Y", "loss": spread(1, 2, 3), "assumption": "t"}]}, "no threat x"),
        (
            {"threats": [{"id": "x", "name": "X", "loss": spread(3, 2, 1), "assumption": "t"}]},
            "low <= likely",
        ),
        ({"measures": [{"id": "a", "name": "A", "kind": "other", "cost": 1}] * 2}, "a is there twice"),
    ],
)
def test_an_incomplete_scenario_is_refused(changes: dict[str, Any], problem: str) -> None:
    with pytest.raises(ValidationError, match=problem):
        scenario(**changes)


@pytest.mark.case("C1-01.1")
def test_an_assumption_that_nothing_rests_on_is_refused() -> None:
    extra = {"id": "extra", "statement": "S", "basis": "B"}
    with pytest.raises(ValidationError, match="nothing rests on the assumption extra"):
        scenario(assumptions=[*scenario().model_dump()["assumptions"], extra])


@pytest.mark.case("C3-01.1")
def test_the_largest_scenario_is_solved() -> None:
    names = [f"m{i}" for i in range(MAX_MEASURES)]
    threats = [f"t{i}" for i in range(MAX_THREATS)]
    given = scenario(
        assumptions=[{"id": f"a{i}", "statement": "S", "basis": "B"} for i in range(MAX_ASSUMPTIONS)],
        threats=[
            {"id": name, "name": name, "loss": spread(1, 2, 3), "assumption": f"a{i}"}
            for i, name in enumerate(threats)
        ],
        measures=[{"id": name, "name": name, "kind": "other", "cost": 1} for name in names],
        effects=[
            {
                "measure": measure,
                "threat": threat,
                "reduction": spread(0.1, 0.2, 0.3),
                "assumption": f"a{(i * 10 + j) % MAX_ASSUMPTIONS}",
            }
            for i, measure in enumerate(names)
            for j, threat in enumerate(threats)
        ],
        limits={"budget": 6},
    )
    found = solve(given)
    assert found.best is not None
    assert len(found.best.measures) == 6
    assert len(found.shifts) == 2 * MAX_ASSUMPTIONS
