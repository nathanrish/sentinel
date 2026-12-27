from collections.abc import Mapping

import numpy as np
import pytest
from numpy.typing import NDArray

from sentinel.research.effects import ASSUMPTIONS, CausalGraph, NotIdentifiedError, estimate

EFFECT = -2.0
# Size makes an organisation patch faster and lose more.
CONFOUNDED = [("size", "patching"), ("size", "loss"), ("patching", "loss")]

type Data = Mapping[str, NDArray[np.float64]]


def simulate(seed: int, rows: int = 400) -> Data:
    random = np.random.default_rng(seed)
    size = random.normal(size=rows)
    patching = (size + random.normal(size=rows) > 0).astype(float)
    # The noise grows with the size, as losses do.
    noise = random.normal(size=rows) * np.exp(size / 4)
    return {"size": size, "patching": patching, "loss": 10 + 3 * size + EFFECT * patching + noise}


@pytest.mark.case("C2-01.1")
def test_the_interval_contains_the_known_effect() -> None:
    graph = CausalGraph(CONFOUNDED)
    found = [estimate(graph, simulate(seed), "patching", "loss") for seed in range(300)]
    covered = sum(item.low <= EFFECT <= item.high for item in found) / len(found)
    # 95% is promised. Of 300 intervals, chance alone moves that by about 2.5 points.
    assert 0.92 <= covered <= 0.98
    assert np.mean([item.effect for item in found]) == pytest.approx(EFFECT, abs=0.05)
    assert found[0].adjusted_for == ("size",)
    assert found[0].assumptions == ASSUMPTIONS


@pytest.mark.case("C2-01.1")
def test_without_the_confounder_the_answer_would_be_wrong() -> None:
    # The same data under a graph that forgets the size: the measure then seems to do harm.
    forgetful = CausalGraph([("patching", "loss")])
    assert estimate(forgetful, simulate(1), "patching", "loss").low > 0


@pytest.mark.case("C2-01.1")
@pytest.mark.parametrize(
    ("arrows", "hidden", "adjusted_for"),
    [
        ([("t", "y")], [], ()),
        # A mediator carries part of the effect and stays out.
        ([("t", "m"), ("m", "y"), ("t", "y")], [], ()),
        # A common effect opens a path once it is held fixed.
        ([("t", "y"), ("t", "c"), ("y", "c")], [], ()),
        # The hidden cause reaches the treatment only through a measured one.
        ([("u", "w"), ("w", "t"), ("u", "y"), ("t", "y")], ["u"], ("w",)),
        # Closed by itself: the two hidden causes only meet in m.
        ([("u", "t"), ("u", "m"), ("v", "m"), ("v", "y"), ("t", "y")], ["u", "v"], ()),
        # Closing the path at m opens it between a and b, so one of them is needed too.
        (
            [("a", "m"), ("b", "m"), ("a", "t"), ("b", "y"), ("m", "t"), ("m", "y"), ("t", "y")],
            [],
            ("b", "m"),
        ),
    ],
)
def test_the_graph_decides_what_is_adjusted_for(
    arrows: list[tuple[str, str]], hidden: list[str], adjusted_for: tuple[str, ...]
) -> None:
    assert CausalGraph(arrows, hidden).adjustment_set("t", "y") == adjusted_for


@pytest.mark.case("C2-01.2")
def test_a_hidden_common_cause_is_named() -> None:
    graph = CausalGraph(CONFOUNDED, hidden=["size"])
    with pytest.raises(NotIdentifiedError, match="also linked through size, which nobody measured"):
        estimate(graph, simulate(1), "patching", "loss")


@pytest.mark.case("C2-01.2")
def test_other_reasons_to_decline_are_given() -> None:
    data = simulate(1)
    graph = CausalGraph(CONFOUNDED)
    with pytest.raises(NotIdentifiedError, match="loss has no effect on patching"):
        estimate(graph, data, "loss", "patching")
    with pytest.raises(NotIdentifiedError, match="Nobody measured loss"):
        estimate(CausalGraph(CONFOUNDED, hidden=["loss"]), data, "patching", "loss")
    with pytest.raises(NotIdentifiedError, match="lacks size"):
        estimate(graph, {name: data[name] for name in ("patching", "loss")}, "patching", "loss")
    with pytest.raises(NotIdentifiedError, match="hardly varies once size is held fixed"):
        estimate(graph, {**data, "patching": 2 * data["size"] + 1}, "patching", "loss")
    with pytest.raises(NotIdentifiedError, match="hardly varies"):
        estimate(graph, {**data, "patching": np.ones(400)}, "patching", "loss")
    with pytest.raises(NotIdentifiedError, match="rows are too few"):
        estimate(graph, simulate(1, rows=20), "patching", "loss")


@pytest.mark.case("C2-01.2")
def test_a_graph_with_a_loop_is_refused() -> None:
    with pytest.raises(ValueError, match="would cause itself"):
        CausalGraph([("a", "b"), ("b", "c"), ("c", "a")])
    with pytest.raises(ValueError, match="not in the graph"):
        CausalGraph(CONFOUNDED, hidden=["age"])


@pytest.mark.case("C2-01.3")
def test_a_hidden_cause_of_the_stated_strength_explains_the_effect_away() -> None:
    data = simulate(2)
    found = estimate(CausalGraph(CONFOUNDED), data, "patching", "loss")
    needed = found.sensitivity.explains_estimate
    assert 0 < found.sensitivity.explains_interval < needed < 1

    # Build a cause that explains exactly this share of what is left of both.
    design = np.column_stack([np.ones(400), data["size"]])

    def left(values: NDArray[np.float64], by: NDArray[np.float64]) -> NDArray[np.float64]:
        rest: NDArray[np.float64] = values - by @ np.linalg.lstsq(by, values)[0]
        return rest / np.linalg.norm(rest)

    treatment = left(data["patching"], design)
    outcome = left(data["loss"], np.column_stack([design, data["patching"]]))
    other = left(np.random.default_rng(3).normal(size=400), np.column_stack([design, treatment, outcome]))
    # Its correlation with the treatment, and with the outcome once the treatment is held fixed.
    share = np.sqrt(needed)
    beside = np.sqrt(1 - needed)
    sign = np.sign(found.effect)
    cause = share * treatment + beside * (sign * share * outcome + beside * other)

    graph = CausalGraph([*CONFOUNDED, ("cause", "patching"), ("cause", "loss")])
    assert estimate(graph, {**data, "cause": cause}, "patching", "loss").effect == pytest.approx(0, abs=1e-9)


@pytest.mark.case("C2-01.3")
def test_measured_variables_give_a_scale_for_the_strength() -> None:
    found = estimate(CausalGraph(CONFOUNDED), simulate(2), "patching", "loss").sensitivity
    assert set(found.measured) == {"size"}
    assert 0.2 < found.measured["size"].treatment < 0.6
    assert 0.6 < found.measured["size"].outcome < 0.95
