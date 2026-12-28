"""Request IDs, access logs, security headers and a safe answer to unexpected errors."""

import logging
import time
import uuid

from fastapi import FastAPI, Request, Response
from starlette.middleware.base import RequestResponseEndpoint

from sentinel.api.caching import cache_control
from sentinel.api.errors import problem_response
from sentinel.platform.logging import log_context

logger = logging.getLogger("sentinel.access")

SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
}


def register_middleware(app: FastAPI) -> None:
    @app.middleware("http")
    async def _wrap_request(request: Request, call_next: RequestResponseEndpoint) -> Response:
        request.state.request_id = str(uuid.uuid4())
        with log_context(request_id=request.state.request_id):
            return await _answer(request, call_next)


async def _answer(request: Request, call_next: RequestResponseEndpoint) -> Response:
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("unhandled error")
        response = problem_response(request, 500, "The server could not complete the request.")
    response.headers.update(SECURITY_HEADERS)
    response.headers["Cache-Control"] = cache_control(request, response)
    response.headers["X-Request-ID"] = request.state.request_id
    logger.info(
        "request",
        extra={
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "duration_ms": round((time.perf_counter() - started) * 1000, 1),
        },
    )
    return response
