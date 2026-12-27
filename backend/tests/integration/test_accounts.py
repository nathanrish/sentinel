import uuid
from datetime import UTC, datetime, timedelta
from threading import Barrier, Thread
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.exc import DBAPIError
from tests.integration.conftest import SAME_ORIGIN, SignIn

from sentinel.accounts import service
from sentinel.accounts.domain import SESSION_LIFETIME, LastAdministratorError, Role
from sentinel.accounts.models import Account, AccountSession, AuditEntry
from sentinel.api.access import SESSION_COOKIE
from sentinel.platform.db import SessionFactory


def signed_in(client: TestClient) -> Any:
    return client.get("/api/v1/session").json()["member"]


def change_role(client: TestClient, account_id: uuid.UUID, role: str = "analyst", **headers: str) -> int:
    response = client.put(
        f"/api/v1/accounts/{account_id}/role", json={"role": role}, headers=headers or SAME_ORIGIN
    )
    return response.status_code


@pytest.mark.case("G1-01.1")
def test_without_a_session_nothing_can_be_written(secure_client: TestClient, add_account: SignIn) -> None:
    account_id = add_account(Role.VIEWER)
    assert change_role(secure_client, account_id) == 401
    secure_client.cookies.set(SESSION_COOKIE, "guessed")
    assert change_role(secure_client, account_id) == 401


@pytest.mark.case("G1-01.2")
def test_a_viewer_is_refused_and_it_is_recorded(
    secure_client: TestClient, sign_in: SignIn, session_factory: SessionFactory
) -> None:
    viewer = sign_in(Role.VIEWER)
    assert change_role(secure_client, viewer, "administrator") == 403
    with session_factory() as session:
        entry = session.scalars(select(AuditEntry)).one()
        assert (entry.account_id, entry.outcome) == (viewer, "refused")
        assert entry.action == "PUT /accounts/{account_id}/role"
        assert session.get_one(Account, viewer).role == Role.VIEWER


@pytest.mark.case("G1-01.4")
@pytest.mark.parametrize("site", ["cross-site", "same-site", "none", None])
def test_a_request_from_another_site_is_refused(
    secure_client: TestClient,
    sign_in: SignIn,
    add_account: SignIn,
    session_factory: SessionFactory,
    site: str | None,
) -> None:
    sign_in(Role.ADMINISTRATOR)
    other = add_account(Role.VIEWER)
    headers = {"Sec-Fetch-Site": site} if site else {"Accept": "*/*"}
    assert change_role(secure_client, other, **headers) == 403
    with session_factory() as session:
        assert session.get_one(Account, other).role == Role.VIEWER


@pytest.mark.case("G1-01.5")
def test_an_administrator_changes_a_role_at_once(
    secure_client: TestClient, sign_in: SignIn, add_account: SignIn, session_factory: SessionFactory
) -> None:
    administrator = sign_in(Role.ADMINISTRATOR)
    other = add_account(Role.VIEWER, "Bo")
    assert change_role(secure_client, other) == 200
    listed = secure_client.get("/api/v1/accounts").json()
    assert [(item["name"], item["role"]) for item in listed] == [("Asha", "administrator"), ("Bo", "analyst")]
    with session_factory() as session:
        entry = session.scalars(select(AuditEntry)).one()
    assert (entry.account_id, entry.outcome, entry.target) == (administrator, "done", f"{other} analyst")
    assert change_role(secure_client, uuid.uuid4()) == 404


@pytest.mark.case("G1-01.5")
def test_the_last_administrator_stays(secure_client: TestClient, sign_in: SignIn) -> None:
    administrator = sign_in(Role.ADMINISTRATOR)
    assert change_role(secure_client, administrator, "viewer") == 409
    assert signed_in(secure_client)["role"] == "administrator"


@pytest.mark.case("G1-01.5")
def test_two_administrators_cannot_demote_each_other(
    session_factory: SessionFactory, add_account: SignIn
) -> None:
    both = [add_account(Role.ADMINISTRATOR), add_account(Role.ADMINISTRATOR)]
    start, refused = Barrier(2), []

    def demote(account_id: uuid.UUID) -> None:
        start.wait()
        try:
            with session_factory.begin() as session:
                service.set_role(session, account_id, Role.VIEWER)
        except LastAdministratorError:
            refused.append(account_id)

    threads = [Thread(target=demote, args=(account_id,)) for account_id in both]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(refused) == 1


@pytest.mark.case("G1-01.6")
def test_a_session_ends(secure_client: TestClient, sign_in: SignIn, session_factory: SessionFactory) -> None:
    sign_in(Role.VIEWER, at=datetime.now(UTC) - SESSION_LIFETIME - timedelta(seconds=1))
    assert signed_in(secure_client) is None

    disabled = sign_in(Role.VIEWER)
    assert signed_in(secure_client) == {"name": "Asha", "role": "viewer"}
    with session_factory.begin() as session:
        session.execute(update(Account).where(Account.id == disabled).values(disabled_at=datetime.now(UTC)))
    assert signed_in(secure_client) is None

    sign_in(Role.VIEWER)
    token = secure_client.cookies[SESSION_COOKIE]
    assert secure_client.delete("/api/v1/session", headers=SAME_ORIGIN).status_code == 204
    secure_client.cookies.set(SESSION_COOKIE, token)
    assert signed_in(secure_client) is None


@pytest.mark.case("G1-01.6")
def test_the_database_does_not_hold_the_token(
    secure_client: TestClient, sign_in: SignIn, session_factory: SessionFactory
) -> None:
    sign_in(Role.VIEWER)
    with session_factory() as session:
        stored = session.scalars(select(AccountSession.token_sha256)).one()
    secure_client.cookies.set(SESSION_COOKIE, stored)
    assert signed_in(secure_client) is None


@pytest.mark.case("G1-01.2")
def test_the_audit_log_cannot_be_changed(
    secure_client: TestClient, sign_in: SignIn, session_factory: SessionFactory
) -> None:
    viewer = sign_in(Role.VIEWER)
    change_role(secure_client, viewer)
    with pytest.raises(DBAPIError, match="append-only"), session_factory.begin() as session:
        session.execute(update(AuditEntry).values(outcome="done"))
