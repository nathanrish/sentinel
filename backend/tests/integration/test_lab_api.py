import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from tests.integration.conftest import SignIn
from tests.lab_data import GOOD, WEAK, challenge, protocol

from sentinel.accounts.domain import Role
from sentinel.lab.domain import Author, AuthorKind, Challenge, Protocol
from sentinel.lab.experiments import Candidate, Experiment, Laboratory
from sentinel.lab.sandbox import Limits, Run, Sandbox, SandboxError
from sentinel.platform.db import SessionFactory

URL = "/api/v1/lab/experiments"
NOW = datetime(2026, 12, 27, 12, tzinfo=UTC)
AGENT = Author(name="proposer/1", kind=AuthorKind.AGENT, knows_until=date(2026, 6, 30))


class Unavailable:
    """Docker, when it stops in the middle."""

    def run(self, program: str, files: Any = None, limits: Limits | None = None) -> Run:
        raise SandboxError("Docker does not answer.")


def submit(
    laboratory: Laboratory, program: str, hour: int, given: Challenge | None = None, **changes: Any
) -> Experiment:
    declared = Protocol.model_validate(protocol(**changes))
    at = NOW + timedelta(hours=hour)
    return laboratory.submit(
        Candidate(f"Candidate {hour}", AGENT, declared, program), given or challenge(), at
    )


@pytest.mark.case("L6-01.3")
def test_every_experiment_is_listed(
    secure_client: TestClient, sign_in: SignIn, sandbox: Sandbox, session_factory: SessionFactory
) -> None:
    laboratory = Laboratory(session_factory, sandbox)
    good, weak = submit(laboratory, GOOD, 0), submit(laboratory, WEAK, 1)
    with pytest.raises(SandboxError):
        submit(Laboratory(session_factory, Unavailable()), GOOD, 2)
    laboratory.repeat(good.id, challenge(), NOW + timedelta(hours=3))

    sign_in(Role.ANALYST)
    unfinished, second, first = secure_client.get(URL).json()
    assert [item["title"] for item in (first, second, unfinished)] == [
        "Candidate 0",
        "Candidate 1",
        "Candidate 2",
    ]
    assert unfinished["runs"] == []
    assert [run["verdict"] for run in second["runs"]] == ["not_better"]
    assert [(run["verdict"], run["reproduced"]) for run in first["runs"]] == [
        ("accepted", None),
        ("accepted", True),
    ]
    assert (first["attempt"], first["foreknowledge"]) == (1, True)
    assert first["author"] == {"name": "proposer/1", "kind": "agent", "knows_until": "2026-06-30"}
    assert [item["id"] for item in secure_client.get(URL, params={"limit": 1}).json()] == [unfinished["id"]]

    detail = secure_client.get(f"{URL}/{weak.id}").json()
    assert (detail["program"], detail["protocol"]["metric"]) == (WEAK, "log_loss")
    assert {name: detail[name] for name in second} == second
    assert secure_client.get(f"{URL}/{uuid.uuid4()}").status_code == 404


@pytest.mark.case("L6-01.4")
def test_only_scores_on_the_same_outcomes_compare(sandbox: Sandbox, session_factory: SessionFactory) -> None:
    laboratory = Laboratory(session_factory, sandbox)
    key = submit(laboratory, GOOD, 0).comparison_key
    assert submit(laboratory, WEAK, 1, seed=2).comparison_key == key
    assert submit(laboratory, WEAK, 2, metric="brier").comparison_key != key
    other = challenge(lambda case: case.update(outcome=not case["outcome"]))
    assert submit(laboratory, WEAK, 3, other).comparison_key != key


@pytest.mark.case("L6-01.5")
def test_viewers_do_not_see_experiments(secure_client: TestClient, sign_in: SignIn) -> None:
    assert secure_client.get(URL).status_code == 401
    sign_in(Role.VIEWER)
    assert secure_client.get(URL).status_code == 403
    assert secure_client.get(f"{URL}/{uuid.uuid4()}").status_code == 403
