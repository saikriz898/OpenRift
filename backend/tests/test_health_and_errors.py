"""Tests for health endpoints, correlation headers, logging redaction, and safe errors."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.logging import redact_secrets
from app.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    db_path = tmp_path / "test.db"
    cfg = Settings(
        environment="local",
        database_mode="sqlite",
        database_url=f"sqlite:///{db_path.as_posix()}",
    )
    app = create_app(cfg)
    return TestClient(app, raise_server_exceptions=False)


def test_healthz_and_readyz_ok(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    r_live = client.get("/healthz", headers={"X-Request-ID": "req-123"})
    assert r_live.status_code == 200
    assert r_live.json()["status"] == "ok"
    assert r_live.headers["X-Request-ID"] == "req-123"
    assert len(r_live.headers["X-Trace-ID"]) == 32

    r_ready = client.get("/readyz")
    assert r_ready.status_code == 200
    assert r_ready.json()["status"] == "ready"
    assert r_ready.json()["database"] == "ok"


def test_readyz_returns_503_when_db_unavailable(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    client.app.state.engine.dispose()  # type: ignore[attr-defined]
    # Point to an invalid dialect/closed file path via a broken engine mock
    from sqlalchemy import create_engine

    client.app.state.engine = create_engine("sqlite:////nonexistent_dir_xyz/bad.db")  # type: ignore[attr-defined]
    r_ready = client.get("/readyz")
    assert r_ready.status_code == 503
    assert r_ready.json()["status"] == "not_ready"


def test_safe_error_envelope_on_404_and_500(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    r_404 = client.get("/does-not-exist")
    assert r_404.status_code == 404
    body = r_404.json()
    assert body["error"]["code"] == "http_404"
    assert "request_id" in body["error"]
    assert "trace_id" in body["error"]

    @client.app.get("/boom")  # type: ignore[attr-defined]
    def boom() -> None:
        raise RuntimeError("secret_key=super_sensitive_value_12345")

    r_500 = client.get("/boom")
    assert r_500.status_code == 500
    err_body = r_500.json()
    assert err_body["error"]["code"] == "internal_error"
    assert "super_sensitive_value_12345" not in str(err_body)


def test_log_secret_redaction() -> None:
    raw = "Connecting postgresql+psycopg://admin:MySecretPass@db.example.com:5432/app"
    sanitized = redact_secrets(raw)
    assert "MySecretPass" not in sanitized
    assert "[REDACTED]" in sanitized
