"""Objects that routes receive from the application."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from sentinel.platform.config import Settings
from sentinel.provenance.snapshots import SnapshotStore, build_snapshot_store


def _session(request: Request) -> Iterator[Session]:
    with request.app.state.session_factory() as session:
        yield session


def _settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def _snapshots(request: Request) -> SnapshotStore:
    return build_snapshot_store(request.app.state.settings, request.app.state.session_factory)


SessionDep = Annotated[Session, Depends(_session)]
SettingsDep = Annotated[Settings, Depends(_settings)]
SnapshotsDep = Annotated[SnapshotStore, Depends(_snapshots)]
