"""Workspace-scoped read-only deployment adapter diagnostics API."""

from __future__ import annotations

from dataclasses import asdict
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.adapters.base import AdapterDiagnosticError
from app.adapters.render import RENDER_CAPABILITY_MATRIX, RenderAdapter
from app.adapters.vercel import VERCEL_CAPABILITY_MATRIX, VercelAdapter
from app.db.models import Membership, Workspace
from app.security.audit import record_audit_event
from app.security.rbac import Permission, Principal, get_db, require_workspace_permission

router = APIRouter(prefix="/api/v1/workspaces/{workspace_id}/adapters", tags=["adapters"])


@router.get("/capabilities")
def list_adapter_capabilities(
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_READ)
    ),
) -> dict[str, object]:
    """Return provider capability matrices for Render and Vercel (read-only)."""
    return {
        "render": asdict(RENDER_CAPABILITY_MATRIX),
        "vercel": asdict(VERCEL_CAPABILITY_MATRIX),
    }


@router.get("/{provider}/diagnostics/services")
def diagnose_provider_services(
    provider: Literal["render", "vercel"],
    team_id: str | None = None,
    x_provider_token: str = Header(..., alias="X-Provider-Token"),
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_READ)
    ),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Run read-only service/project discovery without storing or logging provider tokens."""
    principal, ws, _ = ctx
    try:
        if provider == "render":
            res: object = RenderAdapter(x_provider_token).list_services()
        else:
            res = VercelAdapter(x_provider_token, team_id=team_id).list_projects()
    except AdapterDiagnosticError as exc:
        record_audit_event(
            db,
            action="adapter.diagnostic_failed",
            target_type="provider",
            target_id=provider,
            outcome="denied",
            actor_user_id=principal.user.id,
            workspace_id=ws.id,
            detail=f"Provider {provider} returned HTTP {exc.status_code}.",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Upstream {provider} diagnostic failed (HTTP {exc.status_code}).",
        ) from exc

    record_audit_event(
        db,
        action="adapter.diagnostic_services",
        target_type="provider",
        target_id=provider,
        outcome="success",
        actor_user_id=principal.user.id,
        workspace_id=ws.id,
        detail=f"Read-only {provider} service/project discovery succeeded.",
    )
    db.commit()
    return {"provider": provider, "read_only": True, "data": res}
