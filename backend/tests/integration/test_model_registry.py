from dataclasses import replace
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from tests.integration.conftest import SAME_ORIGIN, Kev, SignIn
from tests.integration.test_listing_forecasts import (
    CUTOFF,
    PUBLISHED,
    QUIET,
    RISKY,
    Sources,
    assessment,
    collect_kev,
    new_cves,
    scores,
)

from sentinel.accounts.domain import Role
from sentinel.accounts.models import AuditEntry
from sentinel.forecasting import registry
from sentinel.forecasting.models import ListingForecastDay, WithheldListingForecast
from sentinel.ingestion.adapters import cve_list, epss
from sentinel.platform.db import SessionFactory

URL = "/api/v1/models/kev-30-days"
SECOND = "kev-30d-logistic/2"


@pytest.fixture(autouse=True)
def two_models(monkeypatch: pytest.MonkeyPatch) -> None:
    [first] = registry.shipped_models().values()
    models = {first.version: first, SECOND: replace(first, version=SECOND, intercept=first.intercept - 1)}
    monkeypatch.setattr(registry, "shipped_models", lambda: models)


def promote(client: TestClient, version: str, replaces: str, **headers: str) -> Any:
    body = {"model_version": version, "replaces": replaces, "reason": "It won its declared test."}
    return client.post(f"{URL}/promotions", json=body, headers=SAME_ORIGIN | headers)


@pytest.mark.case("L5-01.1")
def test_only_an_administrator_promotes(
    secure_client: TestClient, sign_in: SignIn, session_factory: SessionFactory
) -> None:
    # An agent has no account, and neither its name nor the key of its language model is one.
    agent = promote(secure_client, SECOND, registry.FIRST_MODEL, Authorization="Bearer an-open-model")
    assert agent.status_code == 401
    # Nor can code that runs for an agent leave out the person.
    with session_factory.begin() as session, pytest.raises(DBAPIError, match="account_id"):
        session.execute(
            text(
                "INSERT INTO listing_model_promotions (model_version, replaces, reason, account_id, at) "
                "VALUES ('x', 'y', 'z', gen_random_uuid(), now())"
            )
        )
    sign_in(Role.ANALYST)
    assert promote(secure_client, SECOND, registry.FIRST_MODEL).status_code == 403
    assert secure_client.get(URL).json()["serving"] == registry.FIRST_MODEL

    administrator = sign_in(Role.ADMINISTRATOR, "Ravi")
    done = promote(secure_client, SECOND, registry.FIRST_MODEL)
    assert done.status_code == 201, done.text
    found = secure_client.get(URL).json()
    assert found == done.json()
    assert (found["serving"], [model["version"] for model in found["models"]]) == (
        SECOND,
        [registry.FIRST_MODEL, SECOND],
    )
    [promotion] = found["promotions"]
    assert (promotion["author"], promotion["reason"]) == ("Ravi", "It won its declared test.")
    with session_factory() as session:
        entry = session.scalars(select(AuditEntry).where(AuditEntry.account_id == administrator)).one()
    assert entry.target == f"{registry.FIRST_MODEL} to {SECOND}"


@pytest.mark.case("L5-01.2")
@pytest.mark.case("L5-01.5")
def test_a_rollback_serves_the_next_forecast(
    secure_client: TestClient, sign_in: SignIn, session_factory: SessionFactory, kev: Kev
) -> None:
    sources = Sources(session_factory, registry.shipped_models())
    sign_in(Role.ADMINISTRATOR)

    def forecast(number: int) -> None:
        """Everything of the first day once more, some days later."""
        day = PUBLISHED + timedelta(days=number)
        sources.files[cve_list.changes_url(day)] = new_cves(day)
        next_day = day + timedelta(days=1)
        sources.files[cve_list.changes_url(next_day)] = assessment(day)
        sources.files[epss.file_url(next_day)] = scores(next_day, {RISKY: 0.2, QUIET: 0.001})
        collect_kev(kev, CUTOFF + timedelta(days=number, hours=3))
        sources.now = CUTOFF + timedelta(days=number, hours=4)
        sources.service.update()

    forecast(0)
    assert promote(secure_client, SECOND, registry.FIRST_MODEL).status_code == 201
    # A day that was forecast keeps its one forecast.
    sources.service.update()
    forecast(1)
    assert promote(secure_client, registry.FIRST_MODEL, SECOND).status_code == 201
    forecast(2)

    with session_factory() as session:
        days = session.scalars(select(ListingForecastDay).order_by(ListingForecastDay.published_on)).all()
        assert session.scalars(select(WithheldListingForecast)).all() == []
    assert [(day.published_on, day.model_version) for day in days] == [
        (date(2026, 12, 21), registry.FIRST_MODEL),
        (date(2026, 12, 22), SECOND),
        (date(2026, 12, 23), registry.FIRST_MODEL),
    ]
    assert days[1].forecasts[RISKY][0] < days[0].forecasts[RISKY][0]
    assert days[2].forecasts[RISKY][0] == days[0].forecasts[RISKY][0]


@pytest.mark.case("L5-01.3")
def test_a_promotion_stays_on_record(
    secure_client: TestClient, sign_in: SignIn, session_factory: SessionFactory
) -> None:
    sign_in(Role.ADMINISTRATOR)
    promote(secure_client, SECOND, registry.FIRST_MODEL)
    for change in (
        "UPDATE listing_model_promotions SET reason = 'x'",
        "DELETE FROM listing_model_promotions",
    ):
        with session_factory.begin() as session, pytest.raises(DBAPIError, match="append"):
            session.execute(text(change))


@pytest.mark.case("L5-01.4")
def test_a_promotion_that_does_not_fit_is_refused(secure_client: TestClient, sign_in: SignIn) -> None:
    sign_in(Role.ADMINISTRATOR)
    first = registry.FIRST_MODEL
    for version, replaces, reason in (
        ("unknown/1", first, "no such model"),
        (first, first, "already"),
        (first, SECOND, "by now"),
    ):
        refused = promote(secure_client, version, replaces)
        assert (refused.status_code, reason in refused.text) == (409, True), refused.text
    assert secure_client.get(URL).json()["promotions"] == []
