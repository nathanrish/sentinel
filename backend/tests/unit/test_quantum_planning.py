from itertools import pairwise

import pytest
from pydantic import ValidationError

from sentinel.quantum.domain import Exposure, Purpose
from sentinel.quantum.inventory import AssetKind, CryptoAsset, Inventory, System
from sentinel.quantum.planning import (
    Margin,
    MigrationPlan,
    Need,
    PlanningAssumptions,
    Verdict,
    YearRange,
    assess,
    plan,
)

HORIZON = YearRange(low=8, high=20)
KEY = (Purpose.KEY_ESTABLISHMENT,)
BOTH = (Purpose.KEY_ESTABLISHMENT, Purpose.SIGNATURE)


def years(low: float, high: float) -> YearRange:
    return YearRange(low=low, high=high)


def inventory(needs: dict[str, tuple[str, ...]], **exposures: Exposure) -> Inventory:
    """Systems that are vulnerable, unless another exposure is given."""
    found = {name: exposures.get(name, Exposure.VULNERABLE) for name in needs}
    return Inventory(
        spec_version="1.6",
        completeness=1,
        assets=tuple(
            CryptoAsset(
                ref=f"{name}-crypto",
                name="x",
                kind=AssetKind.ALGORITHM,
                exposure=item,
                purposes=KEY,
                facts={},
                refers_to=(),
            )
            for name, item in found.items()
        ),
        systems=tuple(
            System(
                ref=name,
                name=name,
                version=None,
                uses=(f"{name}-crypto",),
                needs=others,
                exposure=found[name],
                purposes=KEY,
            )
            for name, others in needs.items()
        ),
    )


def planned(given: Inventory, *needs: Need) -> MigrationPlan:
    return plan(given, PlanningAssumptions(horizon=HORIZON, horizon_basis="Test.", needs=needs))


def need(system: str, secret_for: YearRange | None, move_takes: YearRange | None = None) -> Need:
    return Need(system=system, secret_for=secret_for, move_takes=move_takes or years(1, 2))


@pytest.mark.case("Q4-01.1")
def test_the_result_is_a_range_and_not_a_date() -> None:
    found = assess(HORIZON, Need(system="a", secret_for=years(5, 10), move_takes=years(1, 3)), KEY)
    # At worst 8 - 10 - 3, at best 20 - 5 - 1.
    assert found == Margin(low=-5, high=14)


@pytest.mark.case("Q4-01.1")
def test_secrecy_does_not_count_for_a_signature() -> None:
    given = Need(system="a", secret_for=years(5, 10), move_takes=years(1, 3))
    assert assess(HORIZON, given, (Purpose.SIGNATURE,)) == Margin(low=5, high=19)
    assert assess(HORIZON, given, BOTH) == Margin(low=-5, high=14)


@pytest.mark.case("Q4-01.1")
def test_without_the_needed_years_there_is_no_result() -> None:
    assert assess(HORIZON, None, KEY) is None
    assert assess(HORIZON, Need(system="a", secret_for=years(1, 2)), KEY) is None
    assert assess(HORIZON, Need(system="a", move_takes=years(1, 2)), KEY) is None
    with pytest.raises(ValidationError, match="low <= high"):
        years(3, 2)


@pytest.mark.case("Q4-01.1")
def test_long_lived_data_goes_first() -> None:
    found = planned(
        inventory({"short": (), "medium": (), "long": (), "open": ()}),
        need("short", years(0, 1)),
        need("medium", years(5, 10)),
        need("long", years(30, 40)),
    )
    # What nobody knows comes before what is in time.
    assert [(step.system, step.verdict) for step in found.steps] == [
        ("long", Verdict.TOO_LATE),
        ("medium", Verdict.DEPENDS),
        ("open", Verdict.UNKNOWN),
        ("short", Verdict.IN_TIME),
    ]
    assert {step.wave for step in found.steps} == {1}


@pytest.mark.case("Q5-01.1")
def test_no_step_comes_before_one_it_needs() -> None:
    # The shop needs the library through a system that itself does not have to move.
    given = inventory(
        {"shop": ("proxy", "database"), "proxy": ("library",), "database": (), "library": ()},
        proxy=Exposure.HYBRID,
    )
    found = planned(given, need("shop", years(30, 40)), need("database", years(5, 10)))
    assert [step.system for step in found.steps] == ["database", "library", "shop"]
    shop = found.steps[-1]
    assert (shop.after, shop.wave) == (("database", "library"), 2)


@pytest.mark.case("Q5-01.1")
def test_what_an_urgent_system_waits_for_is_urgent_too() -> None:
    given = inventory({"shop": ("library",), "library": (), "archive": ()})
    found = planned(
        given, need("shop", years(30, 40)), need("library", years(0, 1)), need("archive", years(5, 10))
    )
    assert [step.system for step in found.steps] == ["library", "archive", "shop"]


@pytest.mark.case("Q5-01.2")
def test_a_cycle_is_reported() -> None:
    given = inventory({"a": ("b",), "b": ("c",), "c": ("a",), "d": ()})
    found = planned(given)
    assert found.steps == ()
    assert found.cycle[0] == found.cycle[-1]
    assert set(found.cycle) == {"a", "b", "c"}
    # In the order in which each needs the next one.
    assert all(
        needed in dict(a=("b",), b=("c",), c=("a",))[system] for system, needed in pairwise(found.cycle)
    )


@pytest.mark.case("Q5-01.2")
def test_a_cycle_through_a_system_that_stays_is_reported() -> None:
    given = inventory({"a": ("b",), "b": ("c",), "c": ("a",)}, b=Exposure.HYBRID)
    assert planned(given).cycle == ("a", "b", "c", "a")
    # One system that needs itself through others is no conflict.
    alone = inventory({"a": ("b",), "b": ("a",)}, b=Exposure.HYBRID)
    assert [(step.system, step.after) for step in planned(alone).steps] == [("a", ())]


@pytest.mark.case("Q5-01.2")
def test_a_cycle_that_does_not_have_to_move_is_no_problem() -> None:
    given = inventory({"a": ("b",), "b": ("a",), "c": ("a",)}, a=Exposure.HYBRID, b=Exposure.HYBRID)
    assert [step.system for step in planned(given).steps] == ["c"]


@pytest.mark.case("Q5-01.1")
def test_unknown_and_weak_systems_are_listed_beside_the_plan() -> None:
    given = inventory({"a": (), "b": (), "c": ()}, a=Exposure.UNKNOWN, b=Exposure.WEAK_TODAY)
    found = planned(given)
    assert ([step.system for step in found.steps], found.to_clarify, found.weak_today) == (
        ["c"],
        ("a",),
        ("b",),
    )


@pytest.mark.case("Q5-01.1")
def test_needs_of_a_system_that_is_not_there_are_refused() -> None:
    with pytest.raises(ValueError, match="not in the inventory: z"):
        planned(inventory({"a": ()}), need("z", years(1, 2)))
    with pytest.raises(ValidationError, match="there twice"):
        planned(inventory({"a": ()}), need("a", None), need("a", None))


@pytest.mark.case("Q5-01.4")
def test_an_asset_that_belongs_to_no_system_is_listed() -> None:
    # Scanners of source code often name algorithms and no system at all.
    given = inventory({"a": ()})
    loose = given.model_copy(update={"systems": ()})
    assert (planned(given).unplaced, planned(loose).unplaced) == ((), ("a-crypto",))
