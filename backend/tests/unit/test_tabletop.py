from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from sentinel.api.app import create_app
from sentinel.platform.config import Settings
from sentinel.scenarios.domain import End
from sentinel.scenarios.exercises import EXERCISES
from sentinel.scenarios.tabletop import EventKind, Exercise, simulate


def timing(low: float, likely: float, high: float, assumption: str) -> dict[str, Any]:
    return {"days": {"low": low, "likely": likely, "high": high}, "assumption": assumption}


def exercise(
    lasts: tuple[float, float, float],
    noticed: tuple[float, float, float],
    response: tuple[float, float, float] = (1, 1, 1),
) -> Exercise:
    return Exercise.model_validate(
        {
            "id": "test",
            "title": "Test",
            "situation": "S",
            "goal": "G",
            "assumptions": [
                {"id": name, "statement": "S", "basis": "B"} for name in ("pace", "eyes", "team")
            ],
            "stages": [
                {
                    "id": name,
                    "name": name,
                    "signs": "S",
                    "questions": ["Q?"],
                    "lasts": timing(*lasts, "pace"),
                    "noticed_after": timing(*noticed, "eyes"),
                }
                for name in ("first", "second")
            ],
            "response": timing(*response, "team"),
        }
    )


@pytest.mark.case("C4-01.1")
@pytest.mark.parametrize("name", EXERCISES)
def test_the_same_seed_gives_the_same_result(name: str) -> None:
    assert simulate(EXERCISES[name], 7) == simulate(EXERCISES[name], 7)
    assert simulate(EXERCISES[name], 7).outcome != simulate(EXERCISES[name], 8).outcome


@pytest.mark.case("C4-01.1")
def test_a_fixed_course_is_played_day_by_day() -> None:
    # Everything takes exactly one day: noticed on day 1 when the first stage ends, stopped a day later.
    found = simulate(exercise((1, 1, 1), (1, 1, 1)), 1)
    assert [(event.day, event.kind, event.stage) for event in found.timeline] == [
        (0, EventKind.ENTERED, "first"),
        (1, EventKind.NOTICED, "first"),
        (1, EventKind.ENTERED, "second"),
        (2, EventKind.STOPPED, "second"),
    ]
    assert (found.outcome.stopped, found.outcome.median_days) == (1, 2)
    assert found.outcome.noticed == {"first": 1, "second": 0}


@pytest.mark.case("C4-01.1")
def test_the_shares_match_the_known_answer() -> None:
    # Each stage lasts one day, and each day the team notices with a chance of 1 in 4. Only the first day
    # leaves time to respond, so a quarter of the intrusions are stopped.
    outcome = simulate(exercise((1, 1, 1), (4, 4, 4)), 1).outcome
    assert outcome.stopped == pytest.approx(0.25, abs=0.04)
    assert outcome.noticed["second"] == pytest.approx(0.75 * 0.25, abs=0.04)


@pytest.mark.case("C4-01.1")
@pytest.mark.parametrize("name", EXERCISES)
def test_each_assumption_is_tried_at_both_ends(name: str) -> None:
    given = EXERCISES[name]
    found = simulate(given, 1)
    shares = {(shift.assumption, shift.end): shift.outcome.stopped for shift in found.shifts}
    assert set(shares) == {(item.id, end) for item in given.assumptions for end in (End.LOW, End.HIGH)}
    # A slower intruder is stopped more often. Slower eyes and a slower team stop fewer.
    for assumption in given.assumptions:
        low, high = shares[assumption.id, End.LOW], shares[assumption.id, End.HIGH]
        better, worse = (high, low) if assumption.id == "pace" else (low, high)
        assert worse <= found.outcome.stopped <= better
        assert worse < better


@pytest.mark.case("C4-01.1")
def test_an_exercise_without_a_stated_assumption_is_refused() -> None:
    content = EXERCISES["supplier"].model_dump()
    with pytest.raises(ValidationError, match="there is no assumption response"):
        Exercise.model_validate(content | {"assumptions": content["assumptions"][:-1]})


@pytest.mark.case("C4-01.1")
def test_the_api_runs_an_exercise() -> None:
    client = TestClient(create_app(Settings()))
    listed = client.get("/api/v1/exercises").json()
    assert [item["id"] for item in listed] == list(EXERCISES)
    first = client.get("/api/v1/exercises/disruption", params={"seed": 3})
    assert first.json() == client.get("/api/v1/exercises/disruption", params={"seed": 3}).json()
    run = first.json()
    assert (run["kind"], run["seed"], run["runs"]) == ("scenario", 3, 1000)
    assert run["timeline"][-1]["kind"] in {"stopped", "goal_reached"}
    assert client.get("/api/v1/exercises/none").status_code == 404
