"""The HTTP application."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from sentinel.api.errors import register_error_handlers
from sentinel.api.middleware import register_middleware
from sentinel.api.routes import (
    accounts,
    attack,
    forecasts,
    graph,
    health,
    overview,
    sources,
    vendors,
    vulnerabilities,
)
from sentinel.platform.config import Settings, get_settings
from sentinel.platform.db import build_engine, build_session_factory, restrict_to_reader_role
from sentinel.platform.logging import configure_logging

API_PREFIX = "/api/v1"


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
    app.state.session_factory = build_session_factory(engine)
    app.state.writer_factory = build_session_factory(writer)
    register_error_handlers(app)
    register_middleware(app)
    for module in (accounts, health, overview, sources, vulnerabilities, vendors, attack, graph, forecasts):
        app.include_router(module.router, prefix=API_PREFIX)
    return app
