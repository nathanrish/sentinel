import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from threading import Barrier, Thread

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select, update
from sqlalchemy.exc import DBAPIError

from sentinel.accounts import service
from sentinel.accounts.domain import SESSION_LIFETIME, LastAdministratorError, Role
from sentinel.accounts.models import Account, AccountSession, AuditEntry
from sentinel.api.access import SESSION_COOKIE
from sentinel.api.app import create_app
from sentinel.platform.config import Settings
from sentinel.platform.db import SessionFactory

SAME_ORIGIN = {"Sec-Fetch-Site": "same-origin"}
SignIn = Callable[..., uuid.UUID]


@pytest.fixture
def client(engine: Engine, settings: Settings) -> Iterator[TestClient]:
    # HTTPS, because the session cookie is sent over nothing else.
    with TestClient(create_app(settings), base_url="https://testserver") as test_client:
        yield test_client


@pytest.fixture
def add_account(session_factory: SessionFactory) -> Callable[..., uuid.UUID]:
    def _add(role: Role, name: str = "Asha") -> uuid.UUID:
        account = Account(
            issuer="https://issuer.test",
            subject=str(uuid.uuid4()),
            name=name,
            role=role,
            created_at=datetime.now(UTC),
        )
        with session_factory.begin() as session:
            session.add(account)
            session.flush()
            return account.id

    return _add


@pytest.fixture
def sign_in(client: TestClient, session_factory: SessionFactory, add_account: SignIn) -> SignIn:
    def _sign_in(role: Role, at: datetime | None = None) -> uuid.UUID:
        account_id = add_account(role)
        with session_factory.begin() as session:
            token = service.start_session(session, account_id, at or datetime.now(UTC))
        client.cookies.set(SESSION_COOKIE, token)
        return account_id

    return _sign_in


def change_role(client: TestClient, account_id: uuid.UUID, role: str = "analyst", **headers: str) -> int:
    response = client.put(
        f"/api/v1/accounts/{account_id}/role", json={"role": role}, headers=headers or SAME_ORIGIN
    )
    return response.status_code


@pytest.mark.case("G1-01.1")
def test_without_a_session_nothing_can_be_written(client: TestClient, add_account: SignIn) -> None:
    account_id = add_account(Role.VIEWER)
    assert change_role(client, account_id) == 401
    client.cookies.set(SESSION_COOKIE, "guessed")
    assert change_role(client, account_id) == 401


@pytest.mark.case("G1-01.2")
def test_a_viewer_is_refused_and_it_is_recorded(
    client: TestClient, sign_in: SignIn, session_factory: SessionFactory
) -> None:
    viewer = sign_in(Role.VIEWER)
    assert change_role(client, viewer, "administrator") == 403
    with session_factory() as session:
        entry = session.scalars(select(AuditEntry)).one()
        assert (entry.account_id, entry.outcome) == (viewer, "refused")
        assert entry.action == "PUT /accounts/{account_id}/role"
        assert session.get_one(Account, viewer).role == Role.VIEWER


@pytest.mark.case("G1-01.4")
@pytest.mark.parametrize("site", ["cross-site", "same-site", "none", None])
def test_a_request_from_another_site_is_refused(
    client: TestClient,
    sign_in: SignIn,
    add_account: SignIn,
    session_factory: SessionFactory,
    site: str | None,
) -> None:
    sign_in(Role.ADMINISTRATOR)
    other = add_account(Role.VIEWER)
    headers = {"Sec-Fetch-Site": site} if site else {"Accept": "*/*"}
    assert change_role(client, other, **headers) == 403
    with session_factory() as session:
        assert session.get_one(Account, other).role == Role.VIEWER


@pytest.mark.case("G1-01.5")
def test_an_administrator_changes_a_role_at_once(
    client: TestClient, sign_in: SignIn, add_account: SignIn, session_factory: SessionFactory
) -> None:
    administrator = sign_in(Role.ADMINISTRATOR)
    other = add_account(Role.VIEWER, "Bo")
    assert change_role(client, other) == 200
    listed = client.get("/api/v1/accounts").json()
    assert [(item["name"], item["role"]) for item in listed] == [("Asha", "administrator"), ("Bo", "analyst")]
    with session_factory() as session:
        entry = session.scalars(select(AuditEntry)).one()
    assert (entry.account_id, entry.outcome, entry.target) == (administrator, "done", f"{other} analyst")
    assert change_role(client, uuid.uuid4()) == 404


@pytest.mark.case("G1-01.5")
def test_the_last_administrator_stays(client: TestClient, sign_in: SignIn) -> None:
    administrator = sign_in(Role.ADMINISTRATOR)
    assert change_role(client, administrator, "viewer") == 409
    assert client.get("/api/v1/session").json()["role"] == "administrator"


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
def test_a_session_ends(client: TestClient, sign_in: SignIn, session_factory: SessionFactory) -> None:
    sign_in(Role.VIEWER, at=datetime.now(UTC) - SESSION_LIFETIME - timedelta(seconds=1))
    assert client.get("/api/v1/session").status_code == 401

    disabled = sign_in(Role.VIEWER)
    assert client.get("/api/v1/session").status_code == 200
    with session_factory.begin() as session:
        session.execute(update(Account).where(Account.id == disabled).values(disabled_at=datetime.now(UTC)))
    assert client.get("/api/v1/session").status_code == 401

    sign_in(Role.VIEWER)
    token = client.cookies[SESSION_COOKIE]
    assert client.delete("/api/v1/session", headers=SAME_ORIGIN).status_code == 204
    client.cookies.set(SESSION_COOKIE, token)
    assert client.get("/api/v1/session").status_code == 401


@pytest.mark.case("G1-01.6")
def test_the_database_does_not_hold_the_token(
    client: TestClient, sign_in: SignIn, session_factory: SessionFactory
) -> None:
    sign_in(Role.VIEWER)
    with session_factory() as session:
        stored = session.scalars(select(AccountSession.token_sha256)).one()
    client.cookies.set(SESSION_COOKIE, stored)
    assert client.get("/api/v1/session").status_code == 401


@pytest.mark.case("G1-01.2")
def test_the_audit_log_cannot_be_changed(
    client: TestClient, sign_in: SignIn, session_factory: SessionFactory
) -> None:
    viewer = sign_in(Role.VIEWER)
    change_role(client, viewer)
    with pytest.raises(DBAPIError, match="append-only"), session_factory.begin() as session:
        session.execute(update(AuditEntry).values(outcome="done"))
