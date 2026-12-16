"""FastAPI modular monolith entrypoint for OpenRift."""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.auth import router as auth_router
from app.api.health import router as health_router
from app.api.intelligence import router as intelligence_router
from app.api.upbi import router as upbi_router
from app.api.workspaces import router as workspaces_router
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import CorrelationMiddleware
from app.core.telemetry import configure_telemetry
from app.db.session import build_engine, build_session_factory
from app.security.rate_limit import AuthRateLimiter

logger = logging.getLogger("openrift.app")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construct and configure the OpenRift FastAPI application."""
    resolved = settings or get_settings()
    configure_logging(resolved.log_level)
    tracer = configure_telemetry(resolved.otel_service_name, enabled=resolved.otel_enabled)

    engine = build_engine(resolved)
    session_factory = build_session_factory(engine)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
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

    return app


app = create_app()
