"""MCP approval issuance endpoint and convenience JSON-RPC gateway (/api/v1/mcp)."""

from __future__ import annotations

import asyncio
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.models import Membership, Workspace
from app.mcp_server.server import McpAuthorizationError, create_mcp_server
from app.security.audit import record_audit_event
from app.security.rbac import (
    Permission,
    Principal,
    get_current_principal,
    get_db,
    require_workspace_permission,
)

router = APIRouter(prefix="/api/v1/mcp", tags=["mcp"])


class McpApprovalRequest(BaseModel):
    operation: Literal["openrift_create_project", "openrift_run_engineering_analysis"]
    params: dict[str, Any]


class JsonRpcRequest(BaseModel):
    jsonrpc: str = "2.0"
    id: str | int | None = None
    method: str
    params: dict[str, Any] = {}


@router.post("/workspaces/{workspace_id}/approvals", status_code=status.HTTP_201_CREATED)
def issue_mcp_write_approval(
    payload: McpApprovalRequest,
    request: Request,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.MCP_WRITE)
    ),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Issue a single-use, parameter-bound approval_token for an MCP write tool."""
    principal, ws, _ = ctx
    token = request.app.state.mcp_approval_store.issue(
        user_id=principal.user.id,
        workspace_id=ws.id,
        operation=payload.operation,
        params=payload.params,
    )
    record_audit_event(
        db,
        action="mcp.approval_issued",
        target_type="mcp_tool",
        target_id=payload.operation,
        outcome="success",
        actor_user_id=principal.user.id,
        workspace_id=ws.id,
        detail=f"Issued single-use approval token for {payload.operation}.",
    )
    db.commit()
    return {"approval_token": token, "operation": payload.operation, "workspace_id": ws.id}


@router.post("")
async def mcp_jsonrpc_gateway(
    payload: JsonRpcRequest,
    request: Request,
    principal: Principal = Depends(get_current_principal),
) -> dict[str, Any]:
    """Stateless JSON-RPC convenience endpoint (native Streamable HTTP is mounted at /mcp)."""
    limiter = request.app.state.rate_limiter
    client_host = request.client.host if request.client else "unknown"
    retry_after = limiter.check_login(f"mcp:{client_host}", f"mcp:{principal.user.id}")
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="MCP rate limit exceeded.",
            headers={"Retry-After": str(retry_after)},
        )

    mcp = create_mcp_server(
        session_factory=request.app.state.session_factory,
        settings=request.app.state.settings,
        actor_user_resolver=lambda _db: principal.user,
        approval_store=request.app.state.mcp_approval_store,
    )

    if payload.method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": payload.id,
            "result": {
                "protocolVersion": "2025-03-26",
                "capabilities": {"tools": {}, "resources": {}, "prompts": {}},
                "serverInfo": {
                    "name": "OpenRift",
                    "version": request.app.state.settings.app_version,
                },
            },
        }

    if payload.method == "tools/list":
        tools = await mcp.list_tools()
        return {
            "jsonrpc": "2.0",
            "id": payload.id,
            "result": {
                "tools": [
                    {
                        "name": t.name,
                        "description": t.description,
                        "inputSchema": t.inputSchema,
                    }
                    for t in tools
                ]
            },
        }

    if payload.method == "tools/call":
        name = str(payload.params.get("name", ""))
        args = dict(payload.params.get("arguments") or {})
        try:
            res = await asyncio.wait_for(mcp.call_tool(name, args), timeout=30.0)
            return {"jsonrpc": "2.0", "id": payload.id, "result": res}
        except McpAuthorizationError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        except Exception as exc:
            cause = getattr(exc, "__cause__", None)
            msg = str(exc)
            if (
                isinstance(cause, McpAuthorizationError)
                or "approval_token" in msg
                or "denied" in msg.lower()
                or "insufficient workspace permissions" in msg.lower()
            ):
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=msg) from exc
            return {
                "jsonrpc": "2.0",
                "id": payload.id,
                "error": {"code": -32000, "message": f"Tool execution error: {type(exc).__name__}"},
            }

    return {
        "jsonrpc": "2.0",
        "id": payload.id,
        "error": {"code": -32601, "message": f"Unsupported MCP method: {payload.method}"},
    }
