import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from tests.integration.conftest import SAME_ORIGIN, SignIn

from sentinel.accounts.domain import Role
from sentinel.accounts.models import AuditEntry
from sentinel.platform.db import SessionFactory
from sentinel.scenarios.example import EXAMPLE

URL = "/api/v1/scenarios"


def content(**changes: Any) -> dict[str, Any]:
    return EXAMPLE.model_dump(mode="json") | changes


def save(client: TestClient, url: str = URL, **body: Any) -> Any:
    return client.post(
        url, json={"reason": "First draft.", "scenario": content()} | body, headers=SAME_ORIGIN
    )


def with_statement(statement: str) -> dict[str, Any]:
    first, *rest = content()["assumptions"]
    return content(assumptions=[first | {"statement": statement}, *rest])


@pytest.mark.case("C1-01.1")
@pytest.mark.parametrize(
    ("missing", "problem"), [("effects", "causal graph"), ("assumptions", "stated assumptions")]
)
def test_a_scenario_without_graph_or_assumptions_is_refused(
    secure_client: TestClient, sign_in: SignIn, missing: str, problem: str
) -> None:
    sign_in(Role.ANALYST)
    response = save(secure_client, scenario=content(**{missing: []}))
    assert response.status_code == 422
    assert problem in response.json()["detail"]
    assert secure_client.get(URL).json() == []


@pytest.mark.case("C1-01.2")
def test_a_changed_assumption_makes_a_new_version(
    secure_client: TestClient, sign_in: SignIn, session_factory: SessionFactory
) -> None:
    sign_in(Role.ANALYST)
    first = save(secure_client)
    assert first.status_code == 201, first.text
    versions = f"{URL}/{first.json()['id']}/versions"

    sign_in(Role.ANALYST, "Bo")
    changed = with_statement("Losses were measured last year.")
    second = save(secure_client, versions, scenario=changed, reason="We measured.", based_on=1)
    assert second.status_code == 201, second.text

    stored = secure_client.get(versions).json()
    assert stored == [second.json(), first.json()]
    assert [(item["version"], item["author"], item["reason"]) for item in stored] == [
        (2, "Bo", "We measured."),
        (1, "Asha", "First draft."),
    ]
    assert [item["scenario"] for item in stored] == [changed, content()]
    assert secure_client.get(URL).json() == [second.json()]
    with session_factory() as session:
        targets = session.scalars(select(AuditEntry.target).order_by(AuditEntry.id)).all()
    assert targets == [f"scenario {first.json()['id']} version {number}" for number in (1, 2)]


@pytest.mark.case("C1-01.3")
def test_a_version_is_never_replaced(
    secure_client: TestClient, sign_in: SignIn, session_factory: SessionFactory
) -> None:
    sign_in(Role.ANALYST)
    versions = f"{URL}/{save(secure_client).json()['id']}/versions"
    assert save(secure_client, versions, based_on=1).status_code == 409
    assert save(secure_client, versions, based_on=1, scenario=with_statement("New.")).status_code == 201
    late = save(secure_client, versions, based_on=1, scenario=with_statement("Other."))
    assert late.status_code == 409
    assert "Start again from the latest version" in late.json()["detail"]
    assert save(secure_client, versions, based_on=9).status_code == 404

    for change in ("UPDATE scenario_versions SET reason = 'x'", "DELETE FROM scenario_versions"):
        with pytest.raises(DBAPIError, match="append-only"), session_factory.begin() as session:
            session.execute(text(change))
    assert [item["version"] for item in secure_client.get(versions).json()] == [2, 1]


@pytest.mark.case("C1-01.4")
def test_only_analysts_read_and_save(secure_client: TestClient, sign_in: SignIn) -> None:
    sign_in(Role.ANALYST)
    versions = f"{URL}/{save(secure_client).json()['id']}/versions"
    secure_client.cookies.clear()
    assert [secure_client.get(url).status_code for url in (URL, versions)] == [401, 401]

    sign_in(Role.VIEWER)
    assert [secure_client.get(url).status_code for url in (URL, versions)] == [403, 403]
    assert save(secure_client).status_code == 403
    assert save(secure_client, versions, based_on=1, scenario=with_statement("New.")).status_code == 403

    sign_in(Role.ANALYST, "Bo")
    assert [secure_client.get(url).status_code for url in (URL, versions)] == [200, 200]
    assert secure_client.get(f"{URL}/{uuid.uuid4()}/versions").status_code == 404


@pytest.mark.case("C3-01.4")
def test_a_result_lists_its_assumptions_and_how_far_they_move_it(
    secure_client: TestClient, sign_in: SignIn
) -> None:
    # Open to everyone, because the example is made up.
    example = secure_client.get(f"{URL}/example").json()
    result = example["result"]
    assert result["kind"] == "scenario"
    names = [item["id"] for item in example["scenario"]["assumptions"]]
    assert [item["id"] for item in result["assumptions"]] == names
    assert len(result["model_assumptions"]) >= 1
    assert [shift["assumption"] for shift in result["shifts"]] == [name for name in names for _ in range(2)]

    sign_in(Role.VIEWER)
    draft = secure_client.post(f"{URL}/plan", json=content(), headers=SAME_ORIGIN)
    assert draft.json() == result
