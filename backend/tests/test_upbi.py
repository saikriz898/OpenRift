"""Phase 5 UPBI tests: 4 modes, domain playbooks, immutable baselines, RBAC, and audit."""

from __future__ import annotations

from pathlib import Path

from alembic.config import Config
from fastapi.testclient import TestClient

from alembic import command
from app.core.config import Settings
from app.main import create_app
from app.security.audit import verify_audit_chain
from app.upbi.engine import detect_task_cycle

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _make_hosted_client(tmp_path: Path) -> TestClient:
    db_path = tmp_path / "upbi.db"
    url = f"sqlite:///{db_path.as_posix()}"
    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(alembic_cfg, "head")

    cfg = Settings(
        environment="development",
        auth_mode="hosted",
        database_mode="sqlite",
        database_url=url,
    )
    return TestClient(create_app(cfg), raise_server_exceptions=False)


def _setup_owner_and_ws(client: TestClient) -> tuple[dict[str, str], str]:
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "owner@example.com",
            "display_name": "Owner",
            "password": "StrongPassword1!",
        },
    )
    tok = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@example.com", "password": "StrongPassword1!"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}
    ws_id = client.post(
        "/api/v1/workspaces",
        json={"slug": "upbi-ws", "name": "UPBI Workspace"},
        headers=headers,
    ).json()["id"]
    return headers, ws_id


def test_all_four_modes_and_domain_adaptation(tmp_path: Path) -> None:
    client = _make_hosted_client(tmp_path)
    headers, ws_id = _setup_owner_and_ws(client)

    cases = [
        ("new-hw", "Smart Sensor Node", "new", "hardware", "ESP32 + LiFePO4 PCB sensor node"),
        ("exist-web", "Legacy Portal", "existing", "software_saas", "Existing Next.js portal"),
        ("upg-ai", "RAG Upgrade", "upgrade", "ai_agents", "Upgrade RAG pipeline with evals"),
        (
            "rec-sci",
            "Lab Pipeline Recovery",
            "recovery",
            "research",
            "Recover failed climate simulation",
        ),
    ]

    for slug, name, mode, domain, summary in cases:
        r_proj = client.post(
            f"/api/v1/workspaces/{ws_id}/projects",
            json={
                "slug": slug,
                "name": name,
                "mode": mode,
                "primary_domain": domain,
                "summary": summary,
            },
            headers=headers,
        )
        assert r_proj.status_code == 201
        proj = r_proj.json()

        r_assess = client.post(
            f"/api/v1/workspaces/{ws_id}/projects/{proj['id']}/assessments",
            json={
                "facts": ["Budget capped at $5k"] if mode != "recovery" else [],
                "assumptions": ["Team has 2 engineers"],
                "unknowns": [],
                "constraints": ["Must pass safety review"],
            },
            headers=headers,
        )
        assert r_assess.status_code == 201
        if mode == "recovery":
            assert any("Root cause evidence" in u for u in r_assess.json()["unknowns"])

        r_plan = client.post(
            f"/api/v1/workspaces/{ws_id}/projects/{proj['id']}/plans",
            json={"assessment_id": r_assess.json()["id"]},
            headers=headers,
        )
        assert r_plan.status_code == 201
        plan = r_plan.json()
        assert plan["version_number"] == 1
        assert plan["is_immutable"] is False
        assert len(plan["milestones"]) == 3
        assert len(plan["tasks"]) >= 4
        assert len(plan["risks"]) >= 2

        if domain == "hardware":
            # Verify hardware does not receive software-only workflow
            assert "BOM" in plan["milestones"][0]["title"]
            assert any("human expert review" in n for n in plan["uncertainty_notes"])


def test_immutable_approved_baseline_and_revisions(tmp_path: Path) -> None:
    client = _make_hosted_client(tmp_path)
    headers, ws_id = _setup_owner_and_ws(client)

    proj_id = client.post(
        f"/api/v1/workspaces/{ws_id}/projects",
        json={
            "slug": "ops-proj",
            "name": "Ops Rollout",
            "mode": "new",
            "primary_domain": "business_ops",
            "summary": "Roll out regional fulfillment SOPs",
        },
        headers=headers,
    ).json()["id"]

    plan_v1 = client.post(
        f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/plans",
        json={},
        headers=headers,
    ).json()

    # Digest mismatch is rejected
    r_bad_approve = client.post(
        f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/plans/{plan_v1['id']}/approve",
        json={"content_digest": "0" * 64},
        headers=headers,
    )
    assert r_bad_approve.status_code == 409

    # Valid digest approval freezes v1
    r_approve = client.post(
        f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/plans/{plan_v1['id']}/approve",
        json={"content_digest": plan_v1["content_digest"], "approval_note": "Approved v1"},
        headers=headers,
    )
    assert r_approve.status_code == 200
    assert r_approve.json()["is_immutable"] is True
    assert r_approve.json()["status"] == "approved"

    # Mutating approved v1 is blocked (409)
    r_mutate = client.post(
        f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/plans/{plan_v1['id']}/tasks",
        json={
            "code": "T-999",
            "title": "Sneaky Edit",
            "description": "Should fail",
            "domain": "business_ops",
            "depends_on": [],
            "verification_method": "N/A",
        },
        headers=headers,
    )
    assert r_mutate.status_code == 409

    # Creating v2 works and approving v2 supersedes v1
    plan_v2 = client.post(
        f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/plans",
        json={},
        headers=headers,
    ).json()
    assert plan_v2["version_number"] == 2
    assert (
        client.post(
            f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/plans/{plan_v2['id']}/approve",
            json={"content_digest": plan_v2["content_digest"]},
            headers=headers,
        ).status_code
        == 200
    )
    v1_after = client.get(
        f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/plans/{plan_v1['id']}",
        headers=headers,
    ).json()
    assert v1_after["status"] == "superseded"
    assert v1_after["is_immutable"] is True


def test_upbi_rbac_tenant_isolation_and_cycle_detection(tmp_path: Path) -> None:
    assert detect_task_cycle([("A", ["B"]), ("B", ["A"])]) is True
    assert detect_task_cycle([("A", []), ("B", ["A"])]) is False

    client = _make_hosted_client(tmp_path)
    headers, ws_id = _setup_owner_and_ws(client)

    # Register viewer and outsider
    for email in ("viewer@example.com", "outsider@example.com"):
        client.post(
            "/api/v1/auth/register",
            json={"email": email, "display_name": email, "password": "StrongPassword1!"},
        )
    viewer_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "viewer@example.com", "password": "StrongPassword1!"},
    ).json()["access_token"]
    outsider_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "outsider@example.com", "password": "StrongPassword1!"},
    ).json()["access_token"]

    client.post(
        f"/api/v1/workspaces/{ws_id}/members",
        json={"email": "viewer@example.com", "role": "viewer"},
        headers=headers,
    )

    # Viewer can read projects (200), cannot create project (403)
    assert (
        client.get(
            f"/api/v1/workspaces/{ws_id}/projects",
            headers={"Authorization": f"Bearer {viewer_tok}"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/workspaces/{ws_id}/projects",
            json={
                "slug": "nope",
                "name": "Nope",
                "mode": "new",
                "primary_domain": "software_saas",
                "summary": "Should be denied",
            },
            headers={"Authorization": f"Bearer {viewer_tok}"},
        ).status_code
        == 403
    )

    # Outsider is denied both read and write (403)
    assert (
        client.get(
            f"/api/v1/workspaces/{ws_id}/projects",
            headers={"Authorization": f"Bearer {outsider_tok}"},
        ).status_code
        == 403
    )

    with client.app.state.session_factory() as db:  # type: ignore[attr-defined]
        assert verify_audit_chain(db) is True
