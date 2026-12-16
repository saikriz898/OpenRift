"""Liveness (/healthz) and readiness (/readyz) endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.db.session import check_database_readiness

router = APIRouter(tags=["health"])


@router.get("/healthz")
async def liveness(request: Request) -> dict[str, str]:
    """Return process liveness status without external dependencies."""
    settings = request.app.state.settings
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
    }


@router.get("/readyz")
async def readiness(request: Request) -> JSONResponse:
    """Verify database readiness before accepting traffic."""
    settings = request.app.state.settings
    db_ok = check_database_readiness(request.app.state.engine)
    payload = {
        "status": "ready" if db_ok else "not_ready",
        "database_mode": settings.database_mode,
        "database": "ok" if db_ok else "unavailable",
    }
    return JSONResponse(status_code=200 if db_ok else 503, content=payload)
