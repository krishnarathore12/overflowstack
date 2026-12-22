import logging
import secrets
import time
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from dataclasses import dataclass

import structlog
from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from fastapi.routing import iter_route_contexts
from sqlalchemy import Engine, event

from app.core.errors import ErrorDetail

REQUEST_ID_HEADER = "X-Request-ID"
REQUEST_ID_BYTES = 8

logger = structlog.stdlib.get_logger(__name__)


@dataclass
class QueryCount:
    total: int = 0


current_queries: ContextVar[QueryCount | None] = ContextVar("current_queries", default=None)


@event.listens_for(Engine, "before_cursor_execute")
def count_query(*_: object) -> None:
    queries = current_queries.get()
    if queries is not None:
        queries.total += 1


def route_template(request: Request) -> str | None:
    matched = request.scope.get("route")
    contexts = iter_route_contexts(request.app.routes)
    return next((context.path for context in contexts if context.original_route is matched), None)


async def log_request(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    request_id = secrets.token_hex(REQUEST_ID_BYTES)
    queries = QueryCount()
    current_queries.set(queries)
    started = time.perf_counter()
    with structlog.contextvars.bound_contextvars(request_id=request_id):
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("unhandled_error")
            response = JSONResponse(
                ErrorDetail(detail="Internal Server Error").model_dump(),
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        response.headers[REQUEST_ID_HEADER] = request_id
        failed = response.status_code >= status.HTTP_500_INTERNAL_SERVER_ERROR
        logger.log(
            logging.ERROR if failed else logging.INFO,
            "request",
            method=request.method,
            path=request.url.path,
            route=route_template(request),
            status=response.status_code,
            duration_ms=round((time.perf_counter() - started) * 1000, 1),
            queries=queries.total,
        )
    return response
