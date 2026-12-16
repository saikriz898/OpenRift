"""Phase 10 E2E & failure-injection tests across Auth, UPBI, Intelligence, MCP, and PORI."""

from __future__ import annotations

import sys
from pathlib import Path

from alembic.config import Config
from fastapi.testclient import TestClient

from alembic import command
from app.core.config import Settings
from app.main import create_app
from app.security.audit import verify_audit_chain

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from workers.pori_worker import PoriWorker  # noqa: E402


def _make_client(tmp_path: Path) -> TestClient:
    db_path = tmp_path / "p10_e2e.db"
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


def test_full_lifecycle_e2e_and_pori_outage_survival(tmp_path: Path) -> None:
    """Verify full OpenRift V1.0 lifecycle end-to-end including PORI outage survival."""
    with _make_client(tmp_path) as client:
        # 1. Auth & Workspace
        assert (
            client.post(
                "/api/v1/auth/register",
                json={
                    "email": "e2e@example.com",
                    "display_name": "E2E",
                    "password": "StrongPassword1!",
                },
            ).status_code
            == 201
        )
        tok = client.post(
            "/api/v1/auth/login",
            json={"email": "e2e@example.com", "password": "StrongPassword1!"},
        ).json()["access_token"]
        h = {"Authorization": f"Bearer {tok}"}
        ws_id = client.post(
            "/api/v1/workspaces",
            json={"slug": "e2e-ws", "name": "E2E Workspace"},
            headers=h,
        ).json()["id"]

        # 2. UPBI Project -> Assessment -> Plan -> Immutable Approval
        proj_id = client.post(
            f"/api/v1/workspaces/{ws_id}/projects",
            json={
                "slug": "booking-app",
                "name": "Booking App",
                "mode": "new",
                "primary_domain": "software_saas",
                "summary": "Production booking app with strict payment idempotency",
            },
            headers=h,
        ).json()["id"]
        plan = client.post(
            f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/plans", json={}, headers=h
        ).json()
        assert (
            client.post(
                f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/plans/{plan['id']}/approve",
                json={"content_digest": plan["content_digest"]},
                headers=h,
            ).status_code
            == 200
        )

        # 3. Intelligence: PIA analysis + KG + EGM
        assert (
            client.post(
                f"/api/v1/workspaces/{ws_id}/intelligence/projects/{proj_id}/analyze",
                json={"proposed_change": "Enable PORI monitoring"},
                headers=h,
            ).status_code
            == 200
        )
        e_id = client.post(
            f"/api/v1/workspaces/{ws_id}/intelligence/projects/{proj_id}/memory",
            json={
                "entry_type": "decision",
                "title": "Payment Idempotency",
                "content": "Never blindly retry payment writes.",
                "provenance": "E2E-ADR-01",
            },
            headers=h,
        ).json()["id"]
        assert (
            client.post(
                f"/api/v1/workspaces/{ws_id}/intelligence/projects/{proj_id}/memory/{e_id}/approve",
                headers=h,
            ).status_code
            == 200
        )

        # 4. PORI Failure Injection: monitored app crashes (503); independent worker still runs
        t_id = client.post(
            f"/api/v1/workspaces/{ws_id}/pori/targets",
            json={
                "name": "Booking API",
                "provider": "render",
                "target_url": "https://booking.openrift.example.com/healthz",
                "failure_threshold": 1,
            },
            headers=h,
        ).json()["id"]
        inc_id = client.post(
            f"/api/v1/workspaces/{ws_id}/pori/targets/{t_id}/probe",
            json={"healthy": False, "status_code": 503, "detail": "OOM crash"},
            headers=h,
        ).json()["incident_id"]
        assert inc_id is not None

        # Enqueue background job & run independent PoriWorker while monitored app is down
        client.post(
            f"/api/v1/workspaces/{ws_id}/pori/jobs",
            json={"job_type": "diag.collect", "idempotency_key": f"diag-{inc_id}"},
            headers=h,
        )
        worker = PoriWorker(
            session_factory=client.app.state.session_factory,  # type: ignore[attr-defined]
            handlers={"diag.collect": lambda _db, _p: {"collected": True}},
        )
        assert worker.run_once() is True

        # Diagnose -> Propose L2 restart -> Approve -> Execute -> Verify Recovery -> RESOLVED
        diag_id = client.post(
            f"/api/v1/workspaces/{ws_id}/pori/incidents/{inc_id}/diagnose",
            json={"facts": ["503 OOM"], "root_causes": ["Worker OOM"]},
            headers=h,
        ).json()["diagnosis_id"]
        prop = client.post(
            f"/api/v1/workspaces/{ws_id}/pori/incidents/{inc_id}/proposals",
            json={
                "diagnosis_id": diag_id,
                "action_level": "L2",
                "provider": "render",
                "operation": "restart_service",
                "params": {"service_id": "srv-booking"},
            },
            headers=h,
        ).json()
        apr_tok = client.post(
            f"/api/v1/workspaces/{ws_id}/pori/incidents/{inc_id}/proposals/{prop['proposal_id']}/approve",
            json={"proposal_digest": prop["proposal_digest"]},
            headers=h,
        ).json()["approval_token"]
        assert (
            client.post(
                f"/api/v1/workspaces/{ws_id}/pori/incidents/{inc_id}/proposals/{prop['proposal_id']}/execute",
                json={"approval_token": apr_tok},
                headers=h,
            ).status_code
            == 200
        )
        ver = client.post(
            f"/api/v1/workspaces/{ws_id}/pori/incidents/{inc_id}/proposals/{prop['proposal_id']}/verify",
            json={"service_healthy": True},
            headers=h,
        )
        assert ver.json()["incident_status"] == "RESOLVED"

        with client.app.state.session_factory() as db:  # type: ignore[attr-defined]
            assert verify_audit_chain(db) is True
