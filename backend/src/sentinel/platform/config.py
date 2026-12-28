"""Application settings, read from environment variables that start with SENTINEL_."""

import re
from datetime import timedelta
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

KEV_FEED_URL = "https://raw.githubusercontent.com/cisagov/kev-data/main/known_exploited_vulnerabilities.json"
# A new edition has a new address, so it takes a change here.
MAPPINGS_URL = (
    "https://raw.githubusercontent.com/center-for-threat-informed-defense/mappings-explorer/main/mappings/kev/"
    "attack-16.1/kev-07.28.2025/enterprise/kev-07.28.2025_attack-16.1-enterprise.json"
)
# One commit of a list that changes often. Each edition is stored, and a newer one takes a change here.
CERTIFICATES_URL = "https://sslbl.abuse.ch/blacklist/sslblacklist.csv"
ACTORS_URL = (
    "https://raw.githubusercontent.com/MISP/misp-galaxy/5b0c8b8b546c12076e38c988ef0dddb84fd5031f/"
    "clusters/threat-actor.json"
)


_NEON_POOLER = re.compile(r"-pooler(?=\.[^/@]*neon\.tech)")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SENTINEL_", frozen=True, hide_input_in_errors=True)

    database_url: SecretStr
    # While the database moves to another server: the new one, used in place of `database_url` (ADR-046).
    new_database_url: SecretStr | None = None
    # Only for a language model in the research lab that needs one.
    lab_model_key: SecretStr | None = None
    # Turn off where many short-lived processes share a database with few connections.
    keep_connections: bool = True
    # Whether the API gives up every right but reading. The role must exist: see the runbook.
    api_uses_reader_role: bool = False
    snapshot_store: Literal["directory", "database"] = "directory"
    snapshot_dir: Path = Path("var/snapshots")
    heartbeat_file: Path = Path("var/worker-heartbeat")
    log_level: str = "INFO"

    # Sign-in with Google. All three are needed. The address is where people open the site.
    google_client_id: str | None = None
    google_client_secret: SecretStr | None = None
    public_url: str | None = Field(default=None, pattern=r"^https?://[^/]+$")
    # The Google address of the person who may manage accounts while nobody else does.
    first_administrator: str | None = None

    backup_store: Literal["none", "directory", "vercel-blob"] = "none"
    backup_dir: Path = Path("var/backups")
    # Backups are made once a day, so this leaves room for a missed one.
    backup_stale_after: timedelta = Field(default=timedelta(hours=48), gt=timedelta(days=1))

    kev_url: str = KEV_FEED_URL
    kev_interval: timedelta = Field(default=timedelta(hours=6), gt=timedelta(minutes=1))
    kev_stale_after: timedelta = Field(default=timedelta(hours=24), gt=timedelta(minutes=1))

    attack_enabled: bool = True

    mappings_enabled: bool = True
    mappings_url: str = MAPPINGS_URL

    actors_enabled: bool = True
    actors_url: str = ACTORS_URL

    certificates_enabled: bool = True
    certificates_url: str = CERTIFICATES_URL

    cve_enabled: bool = True
    # CVEs published longer ago keep only what is needed to find them and no EPSS history, unless in KEV.
    cve_detail_days: int | None = Field(default=None, ge=30)
    cve_database_limit_mb: int | None = Field(default=None, gt=0)

    nvd_enabled: bool = True

    # Nothing shows these forecasts: they build up a record of the model on CVEs that it has not seen.
    new_cve_forecasts_enabled: bool = True

    epss_enabled: bool = True
    # How far back the first collection reads. Older files have another format.
    epss_backfill_days: int = Field(default=90, ge=0, le=1000)

    @property
    def backup_alert_after(self) -> timedelta | None:
        """The age at which a missing backup raises an alert, or None where there are no backups."""
        return None if self.backup_store == "none" else self.backup_stale_after

    @field_validator("database_url", "new_database_url")
    @classmethod
    def _use_psycopg(cls, value: SecretStr | None) -> SecretStr | None:
        """Takes the address as hosts give it, and names the driver."""
        if value is None:
            return None
        scheme, separator, rest = value.get_secret_value().strip().partition("://")
        if not separator or scheme not in ("postgresql+psycopg", "postgresql", "postgres"):
            raise ValueError("must start with postgresql://")
        # Neon's pooler hands each transaction another connection, which breaks the collection lock.
        return SecretStr(f"postgresql+psycopg://{_NEON_POOLER.sub('', rest)}")


@lru_cache
def get_settings() -> Settings:
    return Settings()
