"""Phase 7 tests: native Streamable HTTP MCP, bound single-use approvals, OpenAPI 3.1, and SDKs."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client
from openrift import OpenRiftAuthError, OpenRiftClient, OpenRiftConflictError

from alembic import command
from app.core.config import Settings
from app.main import create_app
from app.security.audit import verify_audit_chain

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _make_client(tmp_path: Path, auth_mode: str = "hosted") -> TestClient:
    tmp_path.mkdir(parents=True, exist_ok=True)
    db_path = tmp_path / f"p7_{auth_mode}.db"
    url = f"sqlite:///{db_path.as_posix()}"
    cfg_al = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg_al.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg_al.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg_al, "head")

    cfg = Settings(
        environment="development" if auth_mode == "hosted" else "local",
        auth_mode=auth_mode,  # type: ignore[arg-type]
        database_mode="sqlite",
        database_url=url,
    )
    return TestClient(create_app(cfg), raise_server_exceptions=False)


def test_openapi_31_and_bound_mcp_approvals(tmp_path: Path) -> None:
    with _make_client(tmp_path, auth_mode="hosted") as client:
        spec = client.get("/openapi.json").json()
        assert spec["openapi"].startswith("3.1")
        assert "/api/v1/mcp" in spec["paths"]
        assert "/api/v1/workspaces/{workspace_id}/projects" in spec["paths"]

        # Unauthenticated native /mcp and /api/v1/mcp both return 401
        assert (
            client.post(
                "/mcp/", json={"jsonrpc": "2.0", "id": 1, "method": "initialize"}
            ).status_code
            == 401
        )
        assert (
            client.post(
                "/api/v1/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "initialize"}
            ).status_code
            == 401
        )

        for email in ("owner@example.com", "viewer@example.com"):
            client.post(
                "/api/v1/auth/register",
                json={"email": email, "display_name": email, "password": "StrongPassword1!"},
            )
        owner_tok = client.post(
            "/api/v1/auth/login",
            json={"email": "owner@example.com", "password": "StrongPassword1!"},
        ).json()["access_token"]
        viewer_tok = client.post(
            "/api/v1/auth/login",
            json={"email": "viewer@example.com", "password": "StrongPassword1!"},
        ).json()["access_token"]

        owner_h = {"Authorization": f"Bearer {owner_tok}"}
        viewer_h = {"Authorization": f"Bearer {viewer_tok}"}

        ws_id = client.post(
            "/api/v1/workspaces",
            json={"slug": "mcp-ws", "name": "MCP WS"},
            headers=owner_h,
        ).json()["id"]
        client.post(
            f"/api/v1/workspaces/{ws_id}/members",
            json={"email": "viewer@example.com", "role": "viewer"},
            headers=owner_h,
        )

        # Write without bound approval_token is blocked (403)
        r_no_app = client.post(
            "/api/v1/mcp",
            json={
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "openrift_create_project",
                    "arguments": {
                        "workspace_id": ws_id,
                        "slug": "p1",
                        "name": "P1",
                        "mode": "new",
                        "primary_domain": "software_saas",
                        "summary": "Build P1",
                    },
                },
            },
            headers=owner_h,
        )
        assert r_no_app.status_code == 403

        # Issue bound approval token for exact params
        project_params = {
            "slug": "p1",
            "name": "P1",
            "mode": "new",
            "primary_domain": "software_saas",
            "summary": "Build P1",
        }
        apr = client.post(
            f"/api/v1/mcp/workspaces/{ws_id}/approvals",
            json={"operation": "openrift_create_project", "params": project_params},
            headers=owner_h,
        )
        assert apr.status_code == 201
        approval_token = apr.json()["approval_token"]

        # Tampered parameter fails (403) and consumes token
        r_tampered = client.post(
            "/api/v1/mcp",
            json={
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "openrift_create_project",
                    "arguments": {
                        "workspace_id": ws_id,
                        **{**project_params, "slug": "hijacked"},
                        "approval_token": approval_token,
                    },
                },
            },
            headers=owner_h,
        )
        assert r_tampered.status_code == 403

        # Re-issue valid token and execute
        approval_token2 = client.post(
            f"/api/v1/mcp/workspaces/{ws_id}/approvals",
            json={"operation": "openrift_create_project", "params": project_params},
            headers=owner_h,
        ).json()["approval_token"]
        r_ok = client.post(
            "/api/v1/mcp",
            json={
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {
                    "name": "openrift_create_project",
                    "arguments": {
                        "workspace_id": ws_id,
                        **project_params,
                        "approval_token": approval_token2,
                    },
                },
            },
            headers=owner_h,
        )
        assert r_ok.status_code == 200

        # Replay of consumed token fails (403)
        r_replay = client.post(
            "/api/v1/mcp",
            json={
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {
                    "name": "openrift_create_project",
                    "arguments": {
                        "workspace_id": ws_id,
                        **project_params,
                        "approval_token": approval_token2,
                    },
                },
            },
            headers=owner_h,
        )
        assert r_replay.status_code == 403

        # Viewer cannot issue write approval (403) but can read via MCP
        assert (
            client.post(
                f"/api/v1/mcp/workspaces/{ws_id}/approvals",
                json={"operation": "openrift_create_project", "params": project_params},
                headers=viewer_h,
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/v1/mcp",
                json={
                    "jsonrpc": "2.0",
                    "id": 7,
                    "method": "tools/call",
                    "params": {
                        "name": "openrift_list_projects",
                        "arguments": {"workspace_id": ws_id},
                    },
                },
                headers=viewer_h,
            ).status_code
            == 200
        )

        with client.app.state.session_factory() as db:  # type: ignore[attr-defined]
            assert verify_audit_chain(db) is True


@pytest.mark.anyio
async def test_native_streamable_http_mcp_client_interoperability(tmp_path: Path) -> None:
    """Verify native Streamable HTTP (/mcp) using the official MCP ClientSession."""
    db_path = tmp_path / "native_mcp.db"
    url = f"sqlite:///{db_path.as_posix()}"
    cfg_al = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg_al.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg_al.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg_al, "head")

    app = create_app(
        Settings(
            environment="local",
            auth_mode="local_first",
            database_mode="sqlite",
            database_url=url,
        )
    )

    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://127.0.0.1:8000",
        ) as http_client:
            ws_res = await http_client.get("/api/v1/workspaces")
            ws_id = ws_res.json()[0]["id"]

            async with streamable_http_client(
                "http://127.0.0.1:8000/mcp/", http_client=http_client
            ) as (read_stream, write_stream, _):
                async with ClientSession(read_stream, write_stream) as session:
                    init_res = await session.initialize()
                    assert init_res.serverInfo.name == "OpenRift"

                    tools_res = await session.list_tools()
                    names = {t.name for t in tools_res.tools}
                    assert "openrift_list_projects" in names
                    assert "openrift_list_agents" in names

                    call_res = await session.call_tool(
                        "openrift_list_agents", arguments={"workspace_id": ws_id}
                    )
                    assert not call_res.isError


def test_python_sdk_live_integration_and_pagination(tmp_path: Path) -> None:
    with _make_client(tmp_path, auth_mode="local_first") as tc:
        tc.get("/api/v1/auth/me")
        sdk = OpenRiftClient(client=tc)  # type: ignore[arg-type]
        assert sdk.healthz().status == "ok"
        ws_id = sdk.list_workspaces()[0].id

        p1 = sdk.create_project(
            ws_id,
            slug="sdk-1",
            name="SDK 1",
            mode="new",
            primary_domain="software_saas",
            summary="First",
        )
        sdk.create_project(
            ws_id,
            slug="sdk-2",
            name="SDK 2",
            mode="upgrade",
            primary_domain="ai_agents",
            summary="Second",
        )

        page1 = sdk.list_projects(ws_id, limit=1, offset=0)
        page2 = sdk.list_projects(ws_id, limit=1, offset=1)
        assert len(page1) == 1 and len(page2) == 1
        assert page1[0].slug == "sdk-1" and page2[0].slug == "sdk-2"

        plan = sdk.generate_plan(ws_id, p1.id)
        approved = sdk.approve_plan(ws_id, p1.id, plan.id, content_digest=plan.content_digest)
        assert approved.is_immutable is True
        assert len(sdk.list_agents(ws_id)) == 12
        assert sdk.list_memory(ws_id, p1.id) == []

        with pytest.raises(OpenRiftConflictError):
            sdk.approve_plan(ws_id, p1.id, plan.id, content_digest=plan.content_digest)

    with _make_client(tmp_path / "h", auth_mode="hosted") as hosted_tc:
        hosted_sdk = OpenRiftClient(client=hosted_tc)  # type: ignore[arg-type]
        with pytest.raises(OpenRiftAuthError):
            hosted_sdk.list_workspaces()
