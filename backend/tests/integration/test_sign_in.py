import base64
import hashlib
import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import parse_qs, parse_qsl, urlsplit

import httpx2
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select, update

from sentinel.accounts.models import Account, AccountSession
from sentinel.api.access import SESSION_COOKIE
from sentinel.api.app import create_app
from sentinel.platform.config import Settings
from sentinel.platform.db import SessionFactory

CLIENT_ID = "sentinel.apps.googleusercontent.com"
ADMINISTRATOR = "asha@gmail.com"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class Google:
    """Google's side of the exchange. Tests change what it says."""

    def __init__(self) -> None:
        self.claims: dict[str, Any] = {}
        self.key = KEY
        self.algorithm = "RS256"
        self.status = 200
        self.challenge = ""

    def visit(self, address: str) -> dict[str, str]:
        """The person agrees. Returns what Google adds to the way back."""
        query = dict(parse_qsl(urlsplit(address).query))
        self.challenge = query["code_challenge"]
        now = datetime.now(UTC)
        self.claims = {
            "iss": "https://accounts.google.com",
            "aud": query["client_id"],
            "sub": "1001",
            "name": "Asha",
            "email": ADMINISTRATOR,
            "email_verified": True,
            "nonce": query["nonce"],
            "iat": now,
            "exp": now + timedelta(hours=1),
        }
        return {"state": query["state"], "code": "one-time-code"}

    def answer(self, request: httpx2.Request) -> httpx2.Response:
        if request.url.host == "www.googleapis.com":
            public = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key()))
            return httpx2.Response(200, json={"keys": [public | {"kid": "1", "use": "sig", "alg": "RS256"}]})
        form = parse_qs(request.read().decode())
        digest = hashlib.sha256(form["code_verifier"][0].encode()).digest()
        assert base64.urlsafe_b64encode(digest).rstrip(b"=").decode() == self.challenge
        assert form["client_secret"] == ["app-secret"]
        assert form["redirect_uri"] == ["https://testserver/api/v1/sign-in/google"]
        key: Any = self.key if self.algorithm == "RS256" else ("" if self.algorithm == "none" else "x" * 32)
        token = jwt.encode(self.claims, key, algorithm=self.algorithm, headers={"kid": "1"})
        return httpx2.Response(self.status, json={"id_token": token})


@pytest.fixture
def google(monkeypatch: pytest.MonkeyPatch) -> Google:
    fake = Google()
    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", lambda _, request: fake.answer(request))
    return fake


@pytest.fixture
def browser(engine: Engine, settings: Settings, google: Google) -> Iterator[TestClient]:
    configured = settings.model_copy(
        update={
            "google_client_id": CLIENT_ID,
            "google_client_secret": type(settings.database_url)("app-secret"),
            "public_url": "https://testserver",
            "first_administrator": "Asha@Gmail.com",
        }
    )
    with TestClient(create_app(configured), base_url="https://testserver", follow_redirects=False) as client:
        yield client


def leave(browser: TestClient) -> str:
    response = browser.get("/api/v1/sign-in")
    assert response.status_code == 303
    return response.headers["location"]


def come_back(browser: TestClient, answer: dict[str, str]) -> str:
    response = browser.get("/api/v1/sign-in/google", params=answer)
    assert response.status_code == 303
    return response.headers["location"]


def signed_in(browser: TestClient) -> Any:
    return browser.get("/api/v1/session").json()["member"]


def sign_in(browser: TestClient, google: Google, **claims: Any) -> Any:
    answer = google.visit(leave(browser))
    google.claims |= claims
    come_back(browser, answer)
    return signed_in(browser)


@pytest.mark.case("G1-01.3")
def test_the_configured_person_becomes_the_first_administrator(browser: TestClient, google: Google) -> None:
    bo = {"sub": "1002", "name": "Bo", "email": "bo@example.org"}
    assert sign_in(browser, google, **bo) == {"name": "Bo", "role": "viewer"}
    assert sign_in(browser, google) == {"name": "Asha", "role": "administrator"}
    # Another Google account, to which the address went later.
    assert sign_in(browser, google, sub="1003") == {"name": "Asha", "role": "viewer"}


@pytest.mark.case("G1-01.3")
@pytest.mark.parametrize(
    "claims", [{"email_verified": False}, {"email": "asha@example.org"}, {"email": None}, {"name": None}]
)
def test_an_address_that_google_does_not_vouch_for_gives_no_rights(
    browser: TestClient, google: Google, claims: dict[str, Any]
) -> None:
    member = sign_in(browser, google, **claims)
    # A missing name alone changes nothing about the address.
    assert member["role"] == ("administrator" if claims == {"name": None} else "viewer")


@pytest.mark.case("G1-01.3")
def test_a_person_keeps_one_account(
    browser: TestClient, google: Google, session_factory: SessionFactory
) -> None:
    sign_in(browser, google)
    assert sign_in(browser, google, name="Asha R", email="new@gmail.com")["name"] == "Asha R"
    with session_factory() as session:
        account = session.scalars(select(Account)).one()
    assert (account.email, account.role) == ("new@gmail.com", "administrator")


@pytest.mark.case("G1-01.7")
@pytest.mark.parametrize(
    "claims",
    [
        {"iss": "https://accounts.evil.test"},
        {"aud": "another-app"},
        {"nonce": "another-attempt"},
        {"nonce": None},
        {"exp": datetime(2026, 1, 1, tzinfo=UTC)},
    ],
)
def test_a_token_for_something_else_signs_nobody_in(
    browser: TestClient, google: Google, claims: dict[str, Any]
) -> None:
    answer = google.visit(leave(browser))
    google.claims |= claims
    assert come_back(browser, answer) == "/command-center?sign-in=failed"
    assert signed_in(browser) is None


@pytest.mark.case("G1-01.7")
@pytest.mark.parametrize(
    "change", [{"key": OTHER_KEY}, {"algorithm": "none"}, {"algorithm": "HS256"}, {"status": 400}]
)
def test_a_forged_token_signs_nobody_in(browser: TestClient, google: Google, change: dict[str, Any]) -> None:
    answer = google.visit(leave(browser))
    vars(google).update(change)
    assert come_back(browser, answer) == "/command-center?sign-in=failed"
    assert signed_in(browser) is None


@pytest.mark.case("G1-01.7")
def test_an_answer_works_once_and_only_in_the_browser_that_asked(browser: TestClient, google: Google) -> None:
    answer = google.visit(leave(browser))
    browser.cookies.clear()
    assert come_back(browser, answer) == "/command-center?sign-in=failed"

    answer = google.visit(leave(browser))
    assert come_back(browser, answer | {"state": "guessed"}) == "/command-center?sign-in=failed"
    # A wrong answer ends the attempt.
    assert come_back(browser, answer) == "/command-center?sign-in=failed"

    answer = google.visit(leave(browser))
    assert come_back(browser, answer) == "/command-center"
    browser.cookies.delete(SESSION_COOKIE)
    assert come_back(browser, answer) == "/command-center?sign-in=failed"
    assert signed_in(browser) is None


@pytest.mark.case("G1-01.7")
def test_cancelling_at_google_signs_nobody_in(browser: TestClient, google: Google) -> None:
    state = google.visit(leave(browser))["state"]
    assert come_back(browser, {"state": state, "error": "access_denied"}) == "/command-center?sign-in=failed"


@pytest.mark.case("G1-01.6")
def test_a_disabled_account_cannot_sign_in(
    browser: TestClient, google: Google, session_factory: SessionFactory
) -> None:
    sign_in(browser, google)
    with session_factory.begin() as session:
        session.execute(update(Account).values(disabled_at=datetime.now(UTC)))
    assert sign_in(browser, google) is None
    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(AccountSession)) == 1


@pytest.mark.case("G1-01.7")
def test_the_session_cookie_is_closed_to_scripts_and_other_sites(browser: TestClient, google: Google) -> None:
    answer = google.visit(leave(browser))
    response = browser.get("/api/v1/sign-in/google", params=answer)
    cookie = next(
        item for item in response.headers.get_list("set-cookie") if item.startswith(SESSION_COOKIE + "=")
    )
    for part in ("HttpOnly", "Secure", "SameSite=lax", "Path=/"):
        assert part in cookie
    assert "Domain" not in cookie


@pytest.mark.case("G1-01.8")
def test_without_settings_there_is_no_sign_in(secure_client: TestClient) -> None:
    assert secure_client.get("/api/v1/sign-in").status_code == 404
    assert secure_client.get("/api/v1/sign-in/google").status_code == 404
    assert secure_client.get("/api/v1/session").json() == {"member": None, "sign_in": False}
