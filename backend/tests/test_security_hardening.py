"""Phase 4 security hardening tests: rate limiting, scrypt, DNS-rebinding, and audit integrity."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select

from alembic import command
from app.core.config import Settings
from app.core.security import hash_password, verify_password
from app.db.models import AuditEvent
from app.main import create_app
from app.security.audit import record_audit_event, verify_audit_chain

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _make_client(
    tmp_path: Path,
    *,
    auth_mode: str = "hosted",
    login_limit: int = 10,
    register_limit: int = 5,
    max_failed_attempts: int = 5,
) -> TestClient:
    tmp_path.mkdir(parents=True, exist_ok=True)
    db_path = tmp_path / f"sec_{auth_mode}.db"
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
        auth_login_rate_limit=login_limit,
        auth_register_rate_limit=register_limit,
        auth_max_failed_attempts=max_failed_attempts,
        auth_lockout_seconds=120,
    )
    app = create_app(cfg)
    return TestClient(app, raise_server_exceptions=False)


def test_registration_and_login_rate_limiting_and_lockout(tmp_path: Path) -> None:
    client = _make_client(tmp_path, register_limit=2, login_limit=10, max_failed_attempts=3)

    # Registration throttling after 2 requests
    for idx in range(2):
        r = client.post(
            "/api/v1/auth/register",
            json={
                "email": f"u{idx}@example.com",
                "display_name": f"User {idx}",
                "password": "StrongPassword123!",
            },
        )
        assert r.status_code == 201

    r_reg_throttled = client.post(
        "/api/v1/auth/register",
        json={
            "email": "u2@example.com",
            "display_name": "User 2",
            "password": "StrongPassword123!",
        },
    )
    assert r_reg_throttled.status_code == 429
    assert "Retry-After" in r_reg_throttled.headers

    # Password-guessing lockout on u0@example.com after 3 failed attempts
    for _ in range(3):
        r_fail = client.post(
            "/api/v1/auth/login",
            json={"email": "u0@example.com", "password": "WrongPassword!"},
        )
        assert r_fail.status_code == 401

    # 4th attempt (even with valid password) is locked out with 429
    r_locked = client.post(
        "/api/v1/auth/login",
        json={"email": "u0@example.com", "password": "StrongPassword123!"},
    )
    assert r_locked.status_code == 429
    assert "Retry-After" in r_locked.headers

    with client.app.state.session_factory() as db:  # type: ignore[attr-defined]
        actions = {ev.action for ev in db.execute(select(AuditEvent)).scalars().all()}
        assert "auth.rate_limited" in actions
        assert "auth.account_locked" in actions
        assert verify_audit_chain(db) is True


def test_scrypt_password_hashing_and_bounds() -> None:
    h1 = hash_password("CorrectHorseBatteryStaple")
    h2 = hash_password("CorrectHorseBatteryStaple")
    assert h1 != h2  # unique 16-byte salts
    assert verify_password("CorrectHorseBatteryStaple", h1) is True
    assert verify_password("WrongPassword", h1) is False

    # Malformed hashes fail closed
    assert verify_password("CorrectHorseBatteryStaple", "") is False
    assert verify_password("CorrectHorseBatteryStaple", "bcrypt$abc$def") is False
    assert verify_password("CorrectHorseBatteryStaple", "scrypt$nothex$nothex") is False
    assert verify_password("CorrectHorseBatteryStaple", "scrypt$00$00") is False

    # Input length bounds
    with pytest.raises(ValueError):
        hash_password("short")
    with pytest.raises(ValueError):
        hash_password("x" * 129)
    assert verify_password("x" * 129, h1) is False


def test_local_first_dns_rebinding_and_workspace_isolation(tmp_path: Path) -> None:
    client = _make_client(tmp_path, auth_mode="local_first")

    # Non-local Host header blocked
    r_bad_host = client.get("/api/v1/auth/me", headers={"Host": "evil.example.com"})
    assert r_bad_host.status_code == 403
    assert r_bad_host.json()["error"]["code"] == "forbidden_host"

    # Non-local Origin header blocked
    r_bad_origin = client.get("/api/v1/auth/me", headers={"Origin": "https://evil.example.com"})
    assert r_bad_origin.status_code == 403
    assert r_bad_origin.json()["error"]["code"] == "forbidden_origin"

    # Localhost succeeds and initializes local default workspace
    r_ok = client.get("/api/v1/auth/me", headers={"Host": "127.0.0.1:8000"})
    assert r_ok.status_code == 200

    # Local default user cannot access another user's workspace
    other_tok = None
    assert (
        client.post(
            "/api/v1/auth/register",
            json={
                "email": "other@example.com",
                "display_name": "Other",
                "password": "OtherPass123!",
            },
        ).status_code
        == 201
    )
    other_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "other@example.com", "password": "OtherPass123!"},
    ).json()["access_token"]
    other_ws = client.post(
        "/api/v1/workspaces",
        json={"slug": "other-private", "name": "Other Private"},
        headers={"Authorization": f"Bearer {other_tok}"},
    ).json()["id"]

    # Local default caller (no bearer token) is denied access to other-private
    assert client.get(f"/api/v1/workspaces/{other_ws}").status_code == 403


def test_audit_ledger_concurrency_and_tamper_detection(tmp_path: Path) -> None:
    client = _make_client(tmp_path, auth_mode="hosted")
    session_factory = client.app.state.session_factory  # type: ignore[attr-defined]

    def _write_ev(i: int) -> None:
        with session_factory() as db:
            record_audit_event(
                db,
                action="concurrent.test",
                target_type="item",
                target_id=f"item-{i}",
                outcome="success",
                detail=f"concurrent event {i}",
            )
            db.commit()

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(_write_ev, range(12)))

    with session_factory() as db:
        assert verify_audit_chain(db) is True
        events = (
            db.execute(select(AuditEvent).order_by(AuditEvent.sequence_no.asc())).scalars().all()
        )
        assert len(events) == 12

        # 1. Detect modified event
        events[3].detail_redacted = "tampered!"
        db.commit()
        assert verify_audit_chain(db) is False

    # 2. Fresh DB: detect deleted event
    db_del = _make_client(tmp_path / "del", auth_mode="hosted").app.state.session_factory  # type: ignore[attr-defined]
    with db_del() as db:
        for i in range(4):
            record_audit_event(
                db, action="del.test", target_type="t", target_id=str(i), outcome="success"
            )
        db.commit()
        ev2 = db.execute(select(AuditEvent).where(AuditEvent.sequence_no == 2)).scalar_one()
        db.delete(ev2)
        db.commit()
        assert verify_audit_chain(db) is False

    # 3. Fresh DB: detect reordered event
    db_reord = _make_client(tmp_path / "reord", auth_mode="hosted").app.state.session_factory  # type: ignore[attr-defined]
    with db_reord() as db:
        for i in range(3):
            record_audit_event(
                db, action="reord.test", target_type="t", target_id=str(i), outcome="success"
            )
        db.commit()
        ev1 = db.execute(select(AuditEvent).where(AuditEvent.sequence_no == 1)).scalar_one()
        ev2 = db.execute(select(AuditEvent).where(AuditEvent.sequence_no == 2)).scalar_one()
        ev1.sequence_no = 99
        db.flush()
        ev2.sequence_no = 1
        db.flush()
        ev1.sequence_no = 2
        db.commit()
        assert verify_audit_chain(db) is False
