"""The HTTP application."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx2
from fastapi import FastAPI

from sentinel.accounts.google import GoogleClient
from sentinel.api.errors import register_error_handlers
from sentinel.api.middleware import register_middleware
from sentinel.api.routes import (
    accounts,
    attack,
    certificates,
    exercises,
    forecasts,
    graph,
    health,
    lab,
    models,
    overview,
    quantum,
    reading_list,
    replay,
    scenarios,
    sign_in,
    sources,
    vendors,
    vulnerabilities,
)
from sentinel.platform.config import Settings, get_settings
from sentinel.platform.db import build_engine, build_session_factory, restrict_to_reader_role
from sentinel.platform.logging import configure_logging

API_PREFIX = "/api/v1"


def _google_client(settings: Settings) -> GoogleClient | None:
    if not (settings.google_client_id and settings.google_client_secret and settings.public_url):
        return None
    return GoogleClient(
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret.get_secret_value(),
        redirect_uri=settings.public_url + sign_in.CALLBACK_PATH,
        http=httpx2.Client(timeout=10),
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    # Reading routes cannot write: the database refuses it.
    engine = build_engine(settings).execution_options(postgresql_readonly=True)
    if settings.api_uses_reader_role:
        restrict_to_reader_role(engine)
    # Only for routes behind `allow` in access.py.
    writer = build_engine(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        engine.dispose()
        writer.dispose()

    app = FastAPI(
        title="SENTINEL API",
        version="0.1.0",
        lifespan=lifespan,
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=None,
        redoc_url=None,
    )
    app.state.settings = settings
    app.state.google = _google_client(settings)
    app.state.session_factory = build_session_factory(engine)
    app.state.writer_factory = build_session_factory(writer)
    register_error_handlers(app)
    register_middleware(app)
    for module in (
        accounts,
        sign_in,
        health,
        overview,
        sources,
        vulnerabilities,
        vendors,
        attack,
        graph,
        certificates,
        forecasts,
        models,
        lab,
        scenarios,
        exercises,
        quantum,
        replay,
        reading_list,
    ):
        app.include_router(module.router, prefix=API_PREFIX)
    return app
