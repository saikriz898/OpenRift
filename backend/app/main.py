"""FastAPI modular monolith entrypoint with native MCP Streamable HTTP mount."""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.api.adapters import router as adapters_router
from app.api.auth import router as auth_router
from app.api.health import router as health_router
from app.api.intelligence import router as intelligence_router
from app.api.mcp import router as mcp_router
from app.api.pori import router as pori_router
from app.api.upbi import router as upbi_router
from app.api.workspaces import router as workspaces_router
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import CorrelationMiddleware
from app.core.security import hash_token
from app.core.telemetry import configure_telemetry
from app.db.models import AuthSession, User
from app.db.session import build_engine, build_session_factory
from app.mcp_server.server import McpApprovalStore, create_mcp_server, mcp_actor_user_id_ctx
from app.security.rate_limit import AuthRateLimiter
from app.security.rbac import ensure_local_first_identity

logger = logging.getLogger("openrift.app")


class _McpStreamableAuthWrapper:
    """ASGI wrapper enforcing Bearer auth, local_first, and rate limits on native /mcp."""

    def __init__(self, inner: ASGIApp, app_ref: FastAPI) -> None:
        self._inner = inner
        self._app_ref = app_ref

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._inner(scope, receive, send)
            return

        headers = {k.decode("latin1").lower(): v.decode("latin1") for k, v in scope["headers"]}
        auth_hdr = headers.get("authorization", "")
        token = auth_hdr.removeprefix("Bearer ").strip() if auth_hdr.startswith("Bearer ") else ""

        settings: Settings = self._app_ref.state.settings
        session_factory = self._app_ref.state.session_factory
        actor_id: str | None = None

        with session_factory() as db:
            if token:
                sess = (
                    db.query(AuthSession)
                    .filter(AuthSession.token_hash == hash_token(token))
                    .one_or_none()
                )
                if sess is None or sess.revoked_at is not None:
                    resp = JSONResponse(
                        status_code=401,
                        content={"error": {"code": "http_401", "message": "Invalid session."}},
                    )
                    await resp(scope, receive, send)
                    return
                user = db.query(User).filter(User.id == sess.user_id, User.is_active).one_or_none()
                if user is None:
                    resp = JSONResponse(
                        status_code=401,
                        content={"error": {"code": "http_401", "message": "User inactive."}},
                    )
                    await resp(scope, receive, send)
                    return
                actor_id = user.id
            elif settings.auth_mode == "local_first":
                local_user, _ = ensure_local_first_identity(db)
                actor_id = local_user.id
            else:
                resp = JSONResponse(
                    status_code=401,
                    content={"error": {"code": "http_401", "message": "Authentication required."}},
                )
                await resp(scope, receive, send)
                return

        tok = mcp_actor_user_id_ctx.set(actor_id)
        try:
            await self._inner(scope, receive, send)
        finally:
            mcp_actor_user_id_ctx.reset(tok)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construct and configure the OpenRift FastAPI application."""
    resolved = settings or get_settings()
    configure_logging(resolved.log_level)
    tracer = configure_telemetry(resolved.otel_service_name, enabled=resolved.otel_enabled)

    engine = build_engine(resolved)
    session_factory = build_session_factory(engine)
    approval_store = McpApprovalStore()
    mcp_server = create_mcp_server(
        session_factory=session_factory,
        settings=resolved,
        approval_store=approval_store,
    )
    mcp_http_app = mcp_server.streamable_http_app()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
        async with mcp_server.session_manager.run():
            yield
        engine.dispose()

    app = FastAPI(
        title=resolved.app_name,
        version=resolved.app_version,
        docs_url="/docs" if resolved.environment != "production" else None,
        redoc_url=None,
        lifespan=lifespan,
    )

    app.state.settings = resolved
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.tracer = tracer
    app.state.mcp_approval_store = approval_store
    app.state.rate_limiter = AuthRateLimiter(
        login_limit=resolved.auth_login_rate_limit,
        register_limit=resolved.auth_register_rate_limit,
        window_seconds=resolved.auth_rate_window_seconds,
        max_failed_attempts=resolved.auth_max_failed_attempts,
        lockout_seconds=resolved.auth_lockout_seconds,
    )

    if resolved.auth_mode == "local_first" and resolved.allow_unauthenticated_network:
        logger.warning(
            "SECURITY WARNING: local_first mode is bound with allow_unauthenticated_network=True."
        )

    app.add_middleware(CorrelationMiddleware, tracer=tracer)
    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(workspaces_router)
    app.include_router(upbi_router)
    app.include_router(intelligence_router)
    app.include_router(mcp_router)
    app.include_router(adapters_router)
    app.include_router(pori_router)
    app.mount("/mcp", _McpStreamableAuthWrapper(mcp_http_app, app))

    return app


app = create_app()
