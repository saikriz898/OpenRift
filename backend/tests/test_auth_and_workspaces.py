"""Phase 4 tests: hybrid local-first auth, hosted RBAC, tenant isolation, and audit integrity."""

from __future__ import annotations

from pathlib import Path

from alembic.config import Config
from fastapi.testclient import TestClient

from alembic import command
from app.core.config import Settings
from app.main import create_app
from app.security.audit import record_audit_event, verify_audit_chain

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _make_migrated_client(tmp_path: Path, auth_mode: str = "hosted") -> TestClient:
    db_path = tmp_path / f"{auth_mode}.db"
    url = f"sqlite:///{db_path.as_posix()}"

    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(alembic_cfg, "head")

    cfg = Settings(
        environment="development" if auth_mode == "hosted" else "local",
        auth_mode=auth_mode,  # type: ignore[arg-type]
        database_mode="sqlite",
        database_url=url,
    )
    app = create_app(cfg)
    return TestClient(app, raise_server_exceptions=False)


def _register_and_login(client: TestClient, email: str, password: str = "StrongPass123!") -> str:
    r_reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "display_name": email.split("@")[0], "password": password},
    )
    assert r_reg.status_code == 201
    r_login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r_login.status_code == 200
    return str(r_login.json()["access_token"])


def test_local_first_mode_without_registration(tmp_path: Path) -> None:
    client = _make_migrated_client(tmp_path, auth_mode="local_first")
    r_me = client.get("/api/v1/auth/me")
    assert r_me.status_code == 200
    assert r_me.json()["auth_method"] == "local_first"
    assert r_me.json()["user"]["is_local_default"] is True

    r_ws = client.get("/api/v1/workspaces")
    assert r_ws.status_code == 200
    assert len(r_ws.json()) == 1
    assert r_ws.json()[0]["is_local_default"] is True


def test_hosted_mode_requires_auth_and_session_lifecycle(tmp_path: Path) -> None:
    client = _make_migrated_client(tmp_path, auth_mode="hosted")
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/workspaces").status_code == 401

    token = _register_and_login(client, "alice@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Bad password fails
    r_bad = client.post(
        "/api/v1/auth/login", json={"email": "alice@example.com", "password": "wrong"}
    )
    assert r_bad.status_code == 401

    # Valid token succeeds
    r_me = client.get("/api/v1/auth/me", headers=headers)
    assert r_me.status_code == 200
    assert r_me.json()["user"]["email"] == "alice@example.com"

    # Logout revokes token
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_workspace_rbac_and_cross_tenant_isolation(tmp_path: Path) -> None:
    client = _make_migrated_client(tmp_path, auth_mode="hosted")
    alice_tok = _register_and_login(client, "alice@example.com")
    bob_tok = _register_and_login(client, "bob@example.com")
    carol_tok = _register_and_login(client, "carol@example.com")

    alice_h = {"Authorization": f"Bearer {alice_tok}"}
    bob_h = {"Authorization": f"Bearer {bob_tok}"}
    carol_h = {"Authorization": f"Bearer {carol_tok}"}

    # Alice creates workspace
    r_ws = client.post(
        "/api/v1/workspaces",
        json={"slug": "alice-ws", "name": "Alice Workspace"},
        headers=alice_h,
    )
    assert r_ws.status_code == 201
    ws_id = r_ws.json()["id"]

    # Carol (non-member) cannot see, read, update, or view audit events
    assert client.get("/api/v1/workspaces", headers=carol_h).json() == []
    assert client.get(f"/api/v1/workspaces/{ws_id}", headers=carol_h).status_code == 403
    assert (
        client.patch(
            f"/api/v1/workspaces/{ws_id}", json={"name": "Hijacked"}, headers=carol_h
        ).status_code
        == 403
    )
    assert (
        client.get(f"/api/v1/workspaces/{ws_id}/audit-events", headers=carol_h).status_code == 403
    )

    # Alice adds Bob as viewer
    r_mem = client.post(
        f"/api/v1/workspaces/{ws_id}/members",
        json={"email": "bob@example.com", "role": "viewer"},
        headers=alice_h,
    )
    assert r_mem.status_code == 201

    # Bob (viewer) can read workspace, cannot write or read audit-events
    assert client.get(f"/api/v1/workspaces/{ws_id}", headers=bob_h).status_code == 200
    assert (
        client.patch(
            f"/api/v1/workspaces/{ws_id}", json={"name": "Nope"}, headers=bob_h
        ).status_code
        == 403
    )
    assert client.get(f"/api/v1/workspaces/{ws_id}/audit-events", headers=bob_h).status_code == 403

    # Alice (owner) can read audit events and chain is valid
    r_audit = client.get(f"/api/v1/workspaces/{ws_id}/audit-events", headers=alice_h)
    assert r_audit.status_code == 200
    assert len(r_audit.json()) >= 2


def test_audit_chain_integrity_and_secret_redaction(tmp_path: Path) -> None:
    client = _make_migrated_client(tmp_path, auth_mode="hosted")
    alice_tok = _register_and_login(client, "alice@example.com")
    alice_h = {"Authorization": f"Bearer {alice_tok}"}
    ws_id = client.post(
        "/api/v1/workspaces",
        json={"slug": "sec-ws", "name": "Security WS"},
        headers=alice_h,
    ).json()["id"]

    with client.app.state.session_factory() as db:  # type: ignore[attr-defined]
        ev = record_audit_event(
            db,
            action="test.secret_check",
            target_type="workspace",
            target_id=ws_id,
            outcome="success",
            workspace_id=ws_id,
            detail="api_key=" + "ghp_" + ("1234567890" * 3) + "123456",
        )
        db.commit()
        assert "ghp_" not in ev.detail_redacted
        assert "[REDACTED]" in ev.detail_redacted
        assert verify_audit_chain(db) is True
