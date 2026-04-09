"""Middleware: inject correlation IDs into every request."""
import uuid

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from shared.logging import bind_correlation_id, clear_correlation_id, get_logger

logger = get_logger(__name__)

CORRELATION_ID_HEADER = "X-Correlation-ID"


class CorrelationIDMiddleware(BaseHTTPMiddleware):
    """Middleware that generates or propagates a correlation ID for each request."""

    async def dispatch(self, request: Request, call_next) -> Response:
        cid = request.headers.get(CORRELATION_ID_HEADER) or str(uuid.uuid4())
        bind_correlation_id(cid)
        request.state.correlation_id = cid
        try:
            response = await call_next(request)
            response.headers[CORRELATION_ID_HEADER] = cid
            return response
        finally:
            clear_correlation_id()
