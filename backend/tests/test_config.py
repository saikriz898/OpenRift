"""Tests for typed configuration and environment validation."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_local_sqlite_defaults() -> None:
    cfg = Settings()
    assert cfg.environment == "local"
    assert cfg.host == "127.0.0.1"
    assert cfg.database_mode == "sqlite"
    assert cfg.database_url.startswith("sqlite")


def test_postgresql_hosted_config() -> None:
    cfg = Settings(
        environment="production",
        database_mode="postgresql",
        database_url="postgresql+psycopg://user:pass@localhost:5432/openrift",
    )
    assert cfg.database_mode == "postgresql"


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
