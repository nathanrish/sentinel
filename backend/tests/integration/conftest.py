import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from sentinel.accounts import service as accounts
from sentinel.accounts.domain import Role
from sentinel.accounts.models import Account
from sentinel.api.access import SESSION_COOKIE
from sentinel.api.app import create_app
from sentinel.ingestion.domain import FetchError
from sentinel.ingestion.service import CollectionResult, CollectionService, kev_source
from sentinel.platform.config import Settings
from sentinel.platform.db import SessionFactory
from sentinel.provenance.snapshots import FileSnapshotStore

SAME_ORIGIN = {"Sec-Fetch-Site": "same-origin"}
SignIn = Callable[..., uuid.UUID]


class StubFetcher:
    """Hands over prepared payloads instead of using the network."""

    def __init__(self) -> None:
        self.payload: bytes | Exception = FetchError("The source answered HTTP 404.")
        self.during_fetch: Callable[[], None] = lambda: None

    def fetch(self, _: str) -> bytes:
        self.during_fetch()
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


class Kev:
    """Collects KEV payloads, each one an hour after the last."""

    def __init__(self, engine: Engine, settings: Settings) -> None:
        self.fetcher = StubFetcher()
        self.now = datetime(2026, 12, 23, 18, tzinfo=UTC)
        self.snapshots = FileSnapshotStore(settings.snapshot_dir)
        self.service = CollectionService(engine, self.fetcher, self.snapshots, clock=lambda: self.now)

    def collect(self, payload: bytes | Exception) -> CollectionResult:
        self.now += timedelta(hours=1)
        self.fetcher.payload = payload
        return self.service.collect(kev_source("https://source.test/kev.json"))


@pytest.fixture
def kev(engine: Engine, settings: Settings) -> Kev:
    return Kev(engine, settings)


@pytest.fixture
def secure_client(engine: Engine, settings: Settings) -> Iterator[TestClient]:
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
def sign_in(secure_client: TestClient, session_factory: SessionFactory, add_account: SignIn) -> SignIn:
    def _sign_in(role: Role, name: str = "Asha", at: datetime | None = None) -> uuid.UUID:
        account_id = add_account(role, name)
        with session_factory.begin() as session:
            token = accounts.start_session(session, account_id, at or datetime.now(UTC))
        secure_client.cookies.set(SESSION_COOKIE, token)
        return account_id

    return _sign_in
