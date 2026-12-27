import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from tests.crypto_data import algorithm, application, bill
from tests.integration.conftest import SAME_ORIGIN, SignIn

from sentinel.accounts.domain import Role
from sentinel.accounts.models import AuditEntry
from sentinel.platform.db import SessionFactory

URL = "/api/v1/quantum/inventories"
ASSUMPTIONS = {
    "horizon": {"low": 8, "high": 20},
    "horizon_basis": "Agreed by the security board.",
    "needs": [
        {
            "system": "shop",
            "secret_for": {"low": 5, "high": 10},
            "move_takes": {"low": 1, "high": 3},
        }
    ],
}


def authorisation(**changes: Any) -> dict[str, Any]:
    return {"given_by": "Head of IT", "scope": "The web shop", "given_on": "2026-01-01"} | changes


def import_bill(client: TestClient, **changes: Any) -> Any:
    body = {"name": "Web shop", "owner": "Shop team", "authorisation": authorisation(), "bill": bill()}
    return client.post(URL, json=body | changes, headers=SAME_ORIGIN)


def today() -> date:
    return datetime.now(UTC).date()


@pytest.mark.case("Q1-01.1")
def test_an_imported_bill_is_kept(
    secure_client: TestClient, sign_in: SignIn, session_factory: SessionFactory
) -> None:
    sign_in(Role.ANALYST)
    saved = import_bill(secure_client)
    assert saved.status_code == 201, saved.text
    found = saved.json()
    assert secure_client.get(f"{URL}/{found['id']}").json() == found
    assert (found["author"], found["authorisation"]["given_by"]) == ("Asha", "Head of IT")

    [summary] = secure_client.get(URL).json()
    assert summary == {
        "id": found["id"],
        "name": "Web shop",
        "owner": "Shop team",
        "author": "Asha",
        "at": found["at"],
        "systems": 4,
        "assets": 7,
        "completeness": found["inventory"]["completeness"],
    }
    with session_factory() as session:
        assert session.scalars(select(AuditEntry.target)).all() == [f"inventory {found['id']}"]


@pytest.mark.case("Q1-01.2")
def test_an_absent_field_is_saved_as_unknown(secure_client: TestClient, sign_in: SignIn) -> None:
    sign_in(Role.ANALYST)
    unnamed = algorithm("new", "Secret Sauce")
    saved = import_bill(secure_client, bill=bill(components=[unnamed], dependencies=[])).json()
    inventory = secure_client.get(f"{URL}/{saved['id']}").json()["inventory"]
    [asset] = inventory["assets"]
    assert (asset["exposure"], asset["facts"]) == ("unknown", {"primitive": None, "parameters": None})
    assert inventory["completeness"] == 0


@pytest.mark.case("Q1-01.3")
def test_without_a_valid_authorisation_nothing_is_imported(
    secure_client: TestClient, sign_in: SignIn
) -> None:
    sign_in(Role.ANALYST)
    yesterday = str(today() - timedelta(days=1))
    # A day of margin, because the test may run over midnight.
    later = str(today() + timedelta(days=2))
    for given in (
        None,
        {},
        authorisation(given_by=" "),
        authorisation(valid_until=yesterday),
        authorisation(given_on=later),
        authorisation(valid_until="2025-01-01"),
    ):
        assert import_bill(secure_client, authorisation=given).status_code == 422, given
    assert secure_client.get(URL).json() == []


@pytest.mark.case("Q1-01.1")
@pytest.mark.parametrize(
    ("broken", "problem"),
    [
        ({"bomFormat": "SPDX"}, "bomFormat"),
        (bill(specVersion="1.4"), "1.6 and 1.7"),
        (bill(components=[application("a"), application("a", version="2")]), "a is there twice"),
    ],
)
def test_a_bill_that_cannot_be_read_is_refused(
    secure_client: TestClient, sign_in: SignIn, broken: dict[str, Any], problem: str
) -> None:
    sign_in(Role.ANALYST)
    response = import_bill(secure_client, bill=broken)
    assert response.status_code == 422
    assert "cannot be read" in response.json()["detail"]
    assert problem in response.json()["detail"]


@pytest.mark.case("Q1-01.4")
def test_only_analysts_see_inventories(secure_client: TestClient, sign_in: SignIn) -> None:
    sign_in(Role.ANALYST)
    one = f"{URL}/{import_bill(secure_client).json()['id']}"

    def answers() -> list[int]:
        plan = secure_client.post(f"{one}/plan", json=ASSUMPTIONS, headers=SAME_ORIGIN)
        return [secure_client.get(URL).status_code, secure_client.get(one).status_code, plan.status_code]

    assert answers() == [200, 200, 200]
    secure_client.cookies.clear()
    assert answers() == [401, 401, 401]
    sign_in(Role.VIEWER)
    assert answers() == [403, 403, 403]
    assert import_bill(secure_client).status_code == 403


@pytest.mark.case("Q1-01.5")
def test_an_inventory_never_changes(
    secure_client: TestClient, sign_in: SignIn, session_factory: SessionFactory
) -> None:
    sign_in(Role.ANALYST)
    import_bill(secure_client)
    for change in ("UPDATE crypto_inventories SET name = 'x'", "DELETE FROM crypto_inventories"):
        with pytest.raises(DBAPIError, match="append-only"), session_factory.begin() as session:
            session.execute(text(change))


@pytest.mark.case("Q5-01.3")
def test_an_inventory_yields_a_plan_that_shows_unknowns(secure_client: TestClient, sign_in: SignIn) -> None:
    sign_in(Role.ANALYST)
    one = f"{URL}/{import_bill(secure_client).json()['id']}"
    plan = secure_client.post(f"{one}/plan", json=ASSUMPTIONS, headers=SAME_ORIGIN).json()
    assert plan["assumptions"] == ASSUMPTIONS
    assert any("Nobody knows when" in text for text in plan["model_assumptions"])
    library, shop = plan["steps"]
    assert (library["system"], library["margin"], library["verdict"]) == ("tls-library", None, "unknown")
    assert (shop["system"], shop["after"], shop["wave"]) == ("shop", ["tls-library"], 2)
    assert (plan["weak_today"], plan["to_clarify"], plan["cycle"]) == (["database"], ["printer"], [])

    unknown = ASSUMPTIONS | {"needs": [{"system": "nowhere"}]}
    refused = secure_client.post(f"{one}/plan", json=unknown, headers=SAME_ORIGIN)
    assert (refused.status_code, "nowhere" in refused.json()["detail"]) == (422, True)
    missing = secure_client.post(f"{URL}/{uuid.uuid4()}/plan", json=ASSUMPTIONS, headers=SAME_ORIGIN)
    assert missing.status_code == 404
