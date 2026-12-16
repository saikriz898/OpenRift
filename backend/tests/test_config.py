"""Tests for typed configuration and environment validation."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_local_sqlite_defaults(monkeypatch: pytest.MonkeyPatch, tmp_path: object) -> None:
    monkeypatch.chdir(tmp_path)  # type: ignore[arg-type]
    cfg = Settings()
    assert cfg.environment == "local"
    assert cfg.host == "127.0.0.1"
    assert cfg.database_mode == "sqlite"
    assert cfg.database_url.startswith("sqlite")


def test_postgresql_hosted_config() -> None:
    cfg = Settings(
        environment="production",
        auth_mode="hosted",
        database_mode="postgresql",
        database_url="postgresql+psycopg://user:pass@localhost:5432/openrift",
    )
    assert cfg.database_mode == "postgresql"
    assert cfg.auth_mode == "hosted"


def test_rejects_local_first_in_production() -> None:
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            auth_mode="local_first",
            database_mode="postgresql",
            database_url="postgresql+psycopg://user:pass@localhost:5432/openrift",
        )


def test_rejects_local_first_public_bind_by_default() -> None:
    with pytest.raises(ValidationError):
        Settings(
            environment="local",
            auth_mode="local_first",
            host="0.0.0.0",
        )


def test_rejects_sqlite_in_production() -> None:
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            database_mode="sqlite",
            database_url="sqlite:///./prod.db",
        )


def test_rejects_mismatched_database_mode_and_url() -> None:
    with pytest.raises(ValidationError):
        Settings(
            database_mode="postgresql",
            database_url="sqlite:///./wrong.db",
        )
