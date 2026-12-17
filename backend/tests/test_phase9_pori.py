"""Phase 9 PORI tests: durable worker, SSRF, monitoring, diagnosis, L1/L2/L3, and verification."""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from alembic.config import Config
from fastapi.testclient import TestClient

from alembic import command
from app.core.config import Settings
from app.db.models import Incident, PoriJob
from app.main import create_app
from app.pori.engine import PoriStateError, transition_incident
from app.pori.queue import (
    CircuitBreaker,
    claim_next_job,
    fail_job,
)
from app.security.audit import verify_audit_chain

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from workers.pori_worker import PoriWorker  # noqa: E402


def _make_client(tmp_path: Path) -> TestClient:
    tmp_path.mkdir(parents=True, exist_ok=True)
    db_path = tmp_path / "p9.db"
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


def _setup_owner_editor_ws(client: TestClient) -> tuple[dict[str, str], dict[str, str], str]:
    for email in ("owner@example.com", "editor@example.com"):
        client.post(
            "/api/v1/auth/register",
            json={"email": email, "display_name": email, "password": "StrongPassword1!"},
        )
    owner_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@example.com", "password": "StrongPassword1!"},
    ).json()["access_token"]
    editor_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "editor@example.com", "password": "StrongPassword1!"},
    ).json()["access_token"]
    owner_h = {"Authorization": f"Bearer {owner_tok}"}
    editor_h = {"Authorization": f"Bearer {editor_tok}"}

    ws_id = client.post(
        "/api/v1/workspaces",
        json={"slug": "pori-ws", "name": "PORI WS"},
        headers=owner_h,
    ).json()["id"]
    client.post(
        f"/api/v1/workspaces/{ws_id}/members",
        json={"email": "editor@example.com", "role": "editor"},
        headers=owner_h,
    )
    return owner_h, editor_h, ws_id


def test_durable_worker_idempotency_lease_recovery_dlq_and_circuit_breaker(tmp_path: Path) -> None:
    with _make_client(tmp_path) as client:
        owner_h, _, ws_id = _setup_owner_editor_ws(client)
        sf = client.app.state.session_factory  # type: ignore[attr-defined]

        # Idempotent enqueue deduplicates identical idempotency_key
        r1 = client.post(
            f"/api/v1/workspaces/{ws_id}/pori/jobs",
            json={"job_type": "health.poll", "idempotency_key": "poll-1", "payload": {"x": 1}},
            headers=owner_h,
        )
        r2 = client.post(
            f"/api/v1/workspaces/{ws_id}/pori/jobs",
            json={"job_type": "health.poll", "idempotency_key": "poll-1", "payload": {"x": 1}},
            headers=owner_h,
        )
        assert r1.json()["created"] is True
        assert r2.json()["created"] is False
        assert r1.json()["id"] == r2.json()["id"]

        # Lease expiry recovery: claim with worker-A, expire lease, reclaim with worker-B
        with sf() as db:
            j = claim_next_job(db, worker_id="worker-A", lease_seconds=60)
            assert j is not None
            j.lease_expires_at = datetime.now(UTC) - timedelta(seconds=5)
            db.commit()

        with sf() as db:
            reclaimed = claim_next_job(db, worker_id="worker-B", lease_seconds=60)
            assert reclaimed is not None and reclaimed.lease_owner == "worker-B"
            # Exhaust retries -> DEAD_LETTER
            reclaimed.attempts = reclaimed.max_attempts
            status_after = fail_job(db, reclaimed, "simulated crash")
            assert status_after == "DEAD_LETTER"
            db.commit()

        # Controlled replay via API
        r_replay = client.post(
            f"/api/v1/workspaces/{ws_id}/pori/jobs/{r1.json()['id']}/replay",
            headers=owner_h,
        )
        assert r_replay.status_code == 200
        assert r_replay.json()["status"] == "QUEUED"

        # Independent PoriWorker runs job to COMPLETED
        worker = PoriWorker(
            session_factory=sf,
            handlers={"health.poll": lambda _db, p: {"ok": True, "echo": p["x"]}},
        )
        assert worker.run_once() is True
        with sf() as db:
            done = db.get(PoriJob, r1.json()["id"])
            assert done is not None and done.status == "COMPLETED"

        # CircuitBreaker opens after threshold failures
        cb = CircuitBreaker(failure_threshold=2, recovery_timeout_sec=60.0)
        assert cb.allow_request("render") is True
        assert cb.record_failure("render") is False
        assert cb.record_failure("render") is True
        assert cb.allow_request("render") is False


def test_ssrf_monitoring_diagnosis_l1_l2_l3_and_verification(tmp_path: Path) -> None:
    with _make_client(tmp_path) as client:
        owner_h, editor_h, ws_id = _setup_owner_editor_ws(client)

        # SSRF blocked
        assert (
            client.post(
                f"/api/v1/workspaces/{ws_id}/pori/targets",
                json={
                    "name": "Metadata",
                    "provider": "http",
                    "target_url": "http://169.254.169.254/latest/meta-data",
                },
                headers=owner_h,
            ).status_code
            == 422
        )

        # Valid target with threshold=2 suppresses transient single failure
        t_res = client.post(
            f"/api/v1/workspaces/{ws_id}/pori/targets",
            json={
                "name": "Public API",
                "provider": "render",
                "target_url": "https://api.openrift.example.com/healthz",
                "failure_threshold": 2,
            },
            headers=owner_h,
        )
        assert t_res.status_code == 201
        t_id = t_res.json()["id"]

        p1 = client.post(
            f"/api/v1/workspaces/{ws_id}/pori/targets/{t_id}/probe",
            json={"healthy": False, "status_code": 503, "detail": "transient"},
            headers=owner_h,
        )
        assert p1.json()["incident_id"] is None

        p2 = client.post(
            f"/api/v1/workspaces/{ws_id}/pori/targets/{t_id}/probe",
            json={"healthy": False, "status_code": 503, "detail": "down"},
            headers=owner_h,
        )
        inc_id = p2.json()["incident_id"]
        assert inc_id is not None

        # Illegal state transition blocked
        with client.app.state.session_factory() as db:  # type: ignore[attr-defined]
            inc_obj = db.get(Incident, inc_id)
            assert inc_obj is not None
            try:
                transition_incident(db, incident=inc_obj, to_status="RESOLVED", actor_id="test")
                raise AssertionError("Expected PoriStateError")
            except PoriStateError:
                pass

        # Diagnose
        d_res = client.post(
            f"/api/v1/workspaces/{ws_id}/pori/incidents/{inc_id}/diagnose",
            json={
                "facts": ["503 returned twice"],
                "assumptions": ["Worker OOM"],
                "unknowns": ["Memory peak"],
                "root_causes": ["Process crash"],
                "confidence": "medium",
            },
            headers=owner_h,
        )
        assert d_res.status_code == 200
        diag_id = d_res.json()["diagnosis_id"]

        # L1 rejects arbitrary/unsafe operation
        assert (
            client.post(
                f"/api/v1/workspaces/{ws_id}/pori/incidents/{inc_id}/proposals",
                json={
                    "diagnosis_id": diag_id,
                    "action_level": "L1",
                    "provider": "render",
                    "operation": "rollback_deploy",
                },
                headers=owner_h,
            ).status_code
            == 403
        )

        # L3 rollback proposal: editor cannot approve (403), owner can approve & execute
        prop_res = client.post(
            f"/api/v1/workspaces/{ws_id}/pori/incidents/{inc_id}/proposals",
            json={
                "diagnosis_id": diag_id,
                "action_level": "L3",
                "provider": "render",
                "operation": "rollback_deploy",
                "params": {"deploy_id": "dep-prev"},
            },
            headers=owner_h,
        )
        assert prop_res.status_code == 201
        prop_id = prop_res.json()["proposal_id"]
        prop_digest = prop_res.json()["proposal_digest"]

        # Editor blocked from L3 approval (403)
        assert (
            client.post(
                f"/api/v1/workspaces/{ws_id}/pori/incidents/{inc_id}/proposals/{prop_id}/approve",
                json={"proposal_digest": prop_digest},
                headers=editor_h,
            ).status_code
            == 403
        )

        # Stale digest rejected (403)
        assert (
            client.post(
                f"/api/v1/workspaces/{ws_id}/pori/incidents/{inc_id}/proposals/{prop_id}/approve",
                json={"proposal_digest": "0" * 64},
                headers=owner_h,
            ).status_code
            == 403
        )

        # Owner approves L3 -> receives single-use token
        apr = client.post(
            f"/api/v1/workspaces/{ws_id}/pori/incidents/{inc_id}/proposals/{prop_id}/approve",
            json={"proposal_digest": prop_digest},
            headers=owner_h,
        )
        assert apr.status_code == 200
        rec_tok = apr.json()["approval_token"]

        # Execute L3
        exe = client.post(
            f"/api/v1/workspaces/{ws_id}/pori/incidents/{inc_id}/proposals/{prop_id}/execute",
            json={"approval_token": rec_tok},
            headers=owner_h,
        )
        assert exe.status_code == 200
        assert exe.json()["incident_status"] == "VERIFYING"

        # Replay of consumed recovery token fails (403)
        assert (
            client.post(
                f"/api/v1/workspaces/{ws_id}/pori/incidents/{inc_id}/proposals/{prop_id}/execute",
                json={"approval_token": rec_tok},
                headers=owner_h,
            ).status_code
            == 403
        )

        # Verify recovery -> RESOLVED
        ver = client.post(
            f"/api/v1/workspaces/{ws_id}/pori/incidents/{inc_id}/proposals/{prop_id}/verify",
            json={"service_healthy": True},
            headers=owner_h,
        )
        assert ver.status_code == 200
        assert ver.json()["incident_status"] == "RESOLVED"
        assert ver.json()["verification_status"] == "RECOVERY_VERIFIED"

        # Full operational report
        rep = client.get(
            f"/api/v1/workspaces/{ws_id}/pori/incidents/{inc_id}/report",
            headers=owner_h,
        )
        assert rep.status_code == 200
        assert rep.json()["incident"]["status"] == "RESOLVED"

        with client.app.state.session_factory() as db:  # type: ignore[attr-defined]
            assert verify_audit_chain(db) is True
