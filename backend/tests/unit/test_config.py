import pytest
from pydantic import ValidationError

from sentinel.platform.config import Settings

URL = "postgresql+psycopg://user:hunter2@db/sentinel"


@pytest.mark.case("S0-01.2")
def test_missing_database_url_is_named(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SENTINEL_DATABASE_URL", raising=False)
    with pytest.raises(ValidationError, match="database_url"):
        Settings()


@pytest.mark.case("S0-01.2", "S0-01.3")
def test_malformed_database_url_is_named_without_its_value() -> None:
    with pytest.raises(ValidationError, match="database_url") as error:
        Settings(database_url="mysql://user:hunter2@db/sentinel")
    assert "hunter2" not in str(error.value)


@pytest.mark.case("S0-01.3")
def test_password_is_hidden_when_settings_are_shown() -> None:
    settings = Settings(database_url=URL)
    assert "hunter2" not in f"{settings!r} {settings} {settings.model_dump_json()}"


@pytest.mark.case("S6-07.6")
@pytest.mark.parametrize(
    ("given", "used"),
    [
        (
            "postgresql://u:p@ep-a-1-pooler.c-2.us-east-1.aws.neon.tech/db?sslmode=require",
            "postgresql+psycopg://u:p@ep-a-1.c-2.us-east-1.aws.neon.tech/db?sslmode=require",
        ),
        ("postgres://u:p@db.example/x-pooler", "postgresql+psycopg://u:p@db.example/x-pooler"),
        (URL, URL),
    ],
)
def test_addresses_work_as_hosts_give_them(given: str, used: str) -> None:
    settings = Settings(database_url=URL, new_database_url=given)
    assert settings.new_database_url is not None
    assert settings.new_database_url.get_secret_value() == used
