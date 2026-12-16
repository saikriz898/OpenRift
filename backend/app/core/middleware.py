"""Request and trace correlation middleware."""

from __future__ import annotations

import logging
import uuid
from urllib.parse import urlparse

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from opentelemetry import trace
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.core.logging import request_id_ctx, trace_id_ctx

logger = logging.getLogger("openrift.http")
_LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1", "testserver"})


def _extract_hostname(host_header: str) -> str:
    raw = host_header.strip().lower()
    if raw.startswith("["):
        end = raw.find("]")
        return raw[1:end] if end != -1 else raw
    return raw.split(":", 1)[0]


class CorrelationMiddleware(BaseHTTPMiddleware):
    """Attach X-Request-ID/X-Trace-ID and enforce localhost Host/Origin guards in local_first."""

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
                settings = request.app.state.settings
                if (
                    settings.auth_mode == "local_first"
                    and not settings.allow_unauthenticated_network
                ):
                    host_hdr = request.headers.get("Host", "")
                    hostname = _extract_hostname(host_hdr)
                    if hostname and hostname not in _LOCAL_HOSTS:
                        logger.warning("Blocked non-local Host header in local_first mode")
                        return JSONResponse(
                            status_code=403,
                            content={
                                "error": {
                                    "code": "forbidden_host",
                                    "message": "Non-local Host header rejected.",
                                    "request_id": req_id,
                                    "trace_id": tr_id,
                                }
                            },
                        )
                    origin_hdr = request.headers.get("Origin")
                    if origin_hdr:
                        origin_host = (urlparse(origin_hdr).hostname or "").lower()
                        if origin_host not in _LOCAL_HOSTS:
                            logger.warning("Blocked non-local Origin header in local_first mode")
                            return JSONResponse(
                                status_code=403,
                                content={
                                    "error": {
                                        "code": "forbidden_origin",
                                        "message": "Cross-origin access rejected.",
                                        "request_id": req_id,
                                        "trace_id": tr_id,
                                    }
                                },
                            )

                response = await call_next(request)
                response.headers["X-Request-ID"] = req_id
                response.headers["X-Trace-ID"] = tr_id
                logger.info("%s %s -> %s", request.method, request.url.path, response.status_code)
                return response
            finally:
                request_id_ctx.reset(req_token)
                trace_id_ctx.reset(tr_token)
