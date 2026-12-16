"""Request and trace correlation middleware."""

from __future__ import annotations

import logging
import uuid

from fastapi import Request, Response
from opentelemetry import trace
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.core.logging import request_id_ctx, trace_id_ctx

logger = logging.getLogger("openrift.http")


class CorrelationMiddleware(BaseHTTPMiddleware):
    """Attach X-Request-ID and X-Trace-ID to every request, span, and log context."""

    def __init__(self, app, tracer: trace.Tracer) -> None:
        super().__init__(app)
        self._tracer = tracer

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        with self._tracer.start_as_current_span(f"{request.method} {request.url.path}") as span:
            ctx = span.get_span_context()
            tr_id = format(ctx.trace_id, "032x") if ctx and ctx.is_valid else uuid.uuid4().hex

            req_token = request_id_ctx.set(req_id)
            tr_token = trace_id_ctx.set(tr_id)
            try:
                response = await call_next(request)
                response.headers["X-Request-ID"] = req_id
                response.headers["X-Trace-ID"] = tr_id
                logger.info("%s %s -> %s", request.method, request.url.path, response.status_code)
                return response
            finally:
                request_id_ctx.reset(req_token)
                trace_id_ctx.reset(tr_token)
