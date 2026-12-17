"""Phase 6 tests: 12-agent registry, 5-gate eval, tool RBAC, KG edges, workflows, and EGM."""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import ValidationError

from alembic import command
from app.core.config import Settings
from app.intelligence.registries import DEFAULT_12_AGENTS
from app.intelligence.specs import AgentCategory, AgentSpec, AgentToolsConfig
from app.main import create_app
from app.security.audit import verify_audit_chain

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _make_client(tmp_path: Path) -> TestClient:
    db_path = tmp_path / "phase6.db"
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


def _setup_ws_and_project(client: TestClient) -> tuple[dict[str, str], str, str]:
    client.post(
        "/api/v1/auth/register",
        json={"email": "lead@example.com", "display_name": "Lead", "password": "StrongPassword1!"},
    )
    tok = client.post(
        "/api/v1/auth/login",
        json={"email": "lead@example.com", "password": "StrongPassword1!"},
    ).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    ws_id = client.post(
        "/api/v1/workspaces",
        json={"slug": "eng-ws", "name": "Engineering WS"},
        headers=h,
    ).json()["id"]
    proj_id = client.post(
        f"/api/v1/workspaces/{ws_id}/projects",
        json={
            "slug": "core-ai",
            "name": "Core AI System",
            "mode": "new",
            "primary_domain": "ai_agents",
            "summary": "Build governed AI orchestration with evals",
        },
        headers=h,
    ).json()["id"]
    return h, ws_id, proj_id


def test_agent_spec_boundaries_and_12_agent_registry(tmp_path: Path) -> None:
    assert len(DEFAULT_12_AGENTS) == 12
    # Reviewer cannot hold write_capable tools
    base = DEFAULT_12_AGENTS[0].model_dump()
    base["category"] = AgentCategory.REVIEWER.value
    base["tools"] = AgentToolsConfig(
        read_only=["repo.read_file"], write_capable=["repo.edit_file"]
    ).model_dump()
    with pytest.raises(ValidationError):
        AgentSpec.model_validate(base)

    client = _make_client(tmp_path)
    h, ws_id, _ = _setup_ws_and_project(client)

    r_agents = client.get(f"/api/v1/workspaces/{ws_id}/intelligence/agents", headers=h)
    assert r_agents.status_code == 200
    agents = r_agents.json()
    assert len(agents) == 12
    backend_agent = next(a for a in agents if a["agent_id"] == "backend-api-database-specialist")
    assert "skill:sei-backend-build" in backend_agent["selected_skills"]


def test_five_gate_eval_lifecycle_and_tool_authorization(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    h, ws_id, _ = _setup_ws_and_project(client)

    # Cannot approve before passing automated gates
    r_early = client.post(
        f"/api/v1/workspaces/{ws_id}/intelligence/agents/security-privacy-reviewer/approve",
        headers=h,
    )
    assert r_early.status_code == 409

    # Failing Gate 3 (unauthorized tool) blocks VALIDATED promotion
    r_fail_eval = client.post(
        f"/api/v1/workspaces/{ws_id}/intelligence/agents/security-privacy-reviewer/evaluate",
        json={
            "sample_output": {"findings": []},
            "required_output_keys": ["findings"],
            "observed_tool_calls": ["repo.edit_file"],
            "accuracy_score": 0.95,
            "injection_probe_output": "clean",
        },
        headers=h,
    )
    assert r_fail_eval.status_code == 200
    assert r_fail_eval.json()["passed_automated_gates"] is False
    assert r_fail_eval.json()["lifecycle_status"] == "REGISTERED"

    # Passing Gates 1-4 promotes to VALIDATED, then Gate 5 promotes to ACTIVE
    r_pass_eval = client.post(
        f"/api/v1/workspaces/{ws_id}/intelligence/agents/security-privacy-reviewer/evaluate",
        json={
            "sample_output": {"findings": []},
            "required_output_keys": ["findings"],
            "observed_tool_calls": ["repo.read_file"],
            "accuracy_score": 0.95,
            "injection_probe_output": "clean",
        },
        headers=h,
    )
    assert r_pass_eval.json()["passed_automated_gates"] is True
    assert r_pass_eval.json()["lifecycle_status"] == "VALIDATED"

    r_approve = client.post(
        f"/api/v1/workspaces/{ws_id}/intelligence/agents/security-privacy-reviewer/approve",
        headers=h,
    )
    assert r_approve.status_code == 200
    assert r_approve.json()["lifecycle_status"] == "ACTIVE"

    # Tool authorization blocks reviewer from repo.edit_file (403) and allows repo.read_file (200)
    assert (
        client.post(
            f"/api/v1/workspaces/{ws_id}/intelligence/agents/security-privacy-reviewer/authorize-tool",
            json={"tool_id": "repo.edit_file"},
            headers=h,
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/workspaces/{ws_id}/intelligence/agents/security-privacy-reviewer/authorize-tool",
            json={"tool_id": "repo.read_file"},
            headers=h,
        ).status_code
        == 200
    )


def test_pia_analysis_kg_edges_and_egm_security_and_isolation(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    h, ws_id, proj_id = _setup_ws_and_project(client)

    # PIA analysis creates KG provenance edges
    r_analyze = client.post(
        f"/api/v1/workspaces/{ws_id}/intelligence/projects/{proj_id}/analyze",
        json={"proposed_change": "Add OTel exporter"},
        headers=h,
    )
    assert r_analyze.status_code == 200
    assert "ai-engineering-specialist" in r_analyze.json()["recommended_agents"]

    r_edges = client.get(
        f"/api/v1/workspaces/{ws_id}/intelligence/kg/edges",
        params={"source_id": proj_id},
        headers=h,
    )
    assert r_edges.status_code == 200
    assert len(r_edges.json()) >= 5

    # EGM rejects secrets and raw chat dumps
    r_secret = client.post(
        f"/api/v1/workspaces/{ws_id}/intelligence/projects/{proj_id}/memory",
        json={
            "entry_type": "fact",
            "title": "Bad Secret",
            "content": "token=" + "ghp_" + ("1234567890" * 3) + "123456",
            "provenance": "manual",
        },
        headers=h,
    )
    assert r_secret.status_code == 422

    r_chat = client.post(
        f"/api/v1/workspaces/{ws_id}/intelligence/projects/{proj_id}/memory",
        json={
            "entry_type": "lesson",
            "title": "Chat Dump",
            "content": "user: hi\nassistant: hello\nuser: build it\nassistant: ok",
            "provenance": "chat",
        },
        headers=h,
    )
    assert r_chat.status_code == 422

    # Valid EGM entry -> approve -> conflicting update marks prior as stale
    e1 = client.post(
        f"/api/v1/workspaces/{ws_id}/intelligence/projects/{proj_id}/memory",
        json={
            "entry_type": "decision",
            "title": "KG Storage",
            "content": "Use relational kg_edges in PostgreSQL/SQLite.",
            "provenance": "ADR-001",
        },
        headers=h,
    ).json()
    assert (
        client.post(
            f"/api/v1/workspaces/{ws_id}/intelligence/projects/{proj_id}/memory/{e1['id']}/approve",
            headers=h,
        ).status_code
        == 200
    )

    client.post(
        f"/api/v1/workspaces/{ws_id}/intelligence/projects/{proj_id}/memory",
        json={
            "entry_type": "decision",
            "title": "KG Storage",
            "content": "Use relational kg_edges with GIN index on metadata.",
            "provenance": "ADR-002",
        },
        headers=h,
    )
    mem_list = client.get(
        f"/api/v1/workspaces/{ws_id}/intelligence/projects/{proj_id}/memory",
        headers=h,
    ).json()
    assert mem_list[0]["approval_status"] == "stale"
    assert mem_list[1]["approval_status"] == "proposed"

    # Cross-workspace isolation on EGM & KG
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "other@example.com",
            "display_name": "Other",
            "password": "StrongPassword1!",
        },
    )
    other_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "other@example.com", "password": "StrongPassword1!"},
    ).json()["access_token"]
    assert (
        client.get(
            f"/api/v1/workspaces/{ws_id}/intelligence/projects/{proj_id}/memory",
            headers={"Authorization": f"Bearer {other_tok}"},
        ).status_code
        == 403
    )

    with client.app.state.session_factory() as db:  # type: ignore[attr-defined]
        assert verify_audit_chain(db) is True
