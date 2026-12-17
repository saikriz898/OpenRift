"""Phase 8 tests: Render & Vercel read-only adapters, capability matrices, RBAC, and audit."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest
from alembic.config import Config
from fastapi.testclient import TestClient

from alembic import command
from app.adapters.base import AdapterDiagnosticError
from app.adapters.render import RENDER_CAPABILITY_MATRIX, RenderAdapter
from app.adapters.vercel import VERCEL_CAPABILITY_MATRIX, VercelAdapter
from app.core.config import Settings
from app.main import create_app
from app.security.audit import verify_audit_chain

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _make_client(tmp_path: Path) -> TestClient:
    db_path = tmp_path / "p8.db"
    url = f"sqlite:///{db_path.as_posix()}"
    cfg_al = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg_al.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg_al.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg_al, "head")

    cfg = Settings(
        environment="development",
        auth_mode="hosted",
        database_mode="sqlite",
        database_url=url,
    )
    return TestClient(create_app(cfg), raise_server_exceptions=False)


def test_render_and_vercel_read_only_adapters_via_mock_transport() -> None:
    def render_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer rnd_secret_123"
        if request.url.path == "/v1/services":
            return httpx.Response(200, json=[{"service": {"id": "srv-1", "name": "openrift-api"}}])
        if request.url.path == "/v1/services/srv-1/deploys":
            return httpx.Response(200, json=[{"deploy": {"id": "dep-1", "status": "live"}}])
        return httpx.Response(429, json={"message": "rate limited"})

    render = RenderAdapter(
        "rnd_secret_123",
        client=httpx.Client(
            base_url="https://api.render.com/v1", transport=httpx.MockTransport(render_handler)
        ),
    )
    assert render.list_services()[0]["service"]["id"] == "srv-1"
    assert render.list_deploys("srv-1")[0]["deploy"]["status"] == "live"
    with pytest.raises(AdapterDiagnosticError) as exc_info:
        render.get_logs("own-1", "srv-1")
    assert "rnd_secret_123" not in str(exc_info.value)

    def vercel_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer vrc_secret_456"
        assert request.url.params.get("teamId") == "team_1"
        if request.url.path == "/v9/projects":
            return httpx.Response(200, json={"projects": [{"id": "prj_1", "name": "openrift-web"}]})
        return httpx.Response(200, json={"deployments": [{"uid": "dpl_1", "state": "READY"}]})

    vercel = VercelAdapter(
        "vrc_secret_456",
        team_id="team_1",
        client=httpx.Client(
            base_url="https://api.vercel.com", transport=httpx.MockTransport(vercel_handler)
        ),
    )
    assert vercel.list_projects()["projects"][0]["id"] == "prj_1"
    assert vercel.list_deployments("prj_1")["deployments"][0]["state"] == "READY"

    # Verify mutating/PORI operations are explicitly unsupported in Phase 8
    assert any("Phase 9" in op for op in RENDER_CAPABILITY_MATRIX.unsupported_operations)
    assert any("Phase 9" in op for op in VERCEL_CAPABILITY_MATRIX.unsupported_operations)


def test_adapter_api_capabilities_rbac_and_isolation(tmp_path: Path) -> None:
    with _make_client(tmp_path) as client:
        for email in ("owner@example.com", "outsider@example.com"):
            client.post(
                "/api/v1/auth/register",
                json={"email": email, "display_name": email, "password": "StrongPassword1!"},
            )
        owner_tok = client.post(
            "/api/v1/auth/login",
            json={"email": "owner@example.com", "password": "StrongPassword1!"},
        ).json()["access_token"]
        outsider_tok = client.post(
            "/api/v1/auth/login",
            json={"email": "outsider@example.com", "password": "StrongPassword1!"},
        ).json()["access_token"]

        owner_h = {"Authorization": f"Bearer {owner_tok}"}
        ws_id = client.post(
            "/api/v1/workspaces",
            json={"slug": "adp-ws", "name": "Adapter WS"},
            headers=owner_h,
        ).json()["id"]

        r_caps = client.get(
            f"/api/v1/workspaces/{ws_id}/adapters/capabilities",
            headers=owner_h,
        )
        assert r_caps.status_code == 200
        assert "render" in r_caps.json() and "vercel" in r_caps.json()

        # Cross-workspace outsider denied (403)
        assert (
            client.get(
                f"/api/v1/workspaces/{ws_id}/adapters/capabilities",
                headers={"Authorization": f"Bearer {outsider_tok}"},
            ).status_code
            == 403
        )

        with client.app.state.session_factory() as db:  # type: ignore[attr-defined]
            assert verify_audit_chain(db) is True
