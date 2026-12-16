"""Alembic migration tests for SQLite (online) and PostgreSQL (offline DDL generation)."""

from __future__ import annotations

import io
from contextlib import redirect_stdout
from pathlib import Path

from alembic.config import Config
from sqlalchemy import create_engine, inspect

from alembic import command

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _alembic_cfg(url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


def test_sqlite_upgrade_and_downgrade(tmp_path: Path) -> None:
    db_file = tmp_path / "migrated.db"
    url = f"sqlite:///{db_file.as_posix()}"
    cfg = _alembic_cfg(url)

    command.upgrade(cfg, "head")
    engine = create_engine(url)
    tables = set(inspect(engine).get_table_names())
    assert {
        "system_metadata",
        "users",
        "auth_sessions",
        "workspaces",
        "memberships",
        "audit_events",
        "alembic_version",
    }.issubset(tables)

    command.downgrade(cfg, "base")
    tables_after = set(inspect(engine).get_table_names())
    assert "system_metadata" not in tables_after
    assert "users" not in tables_after
    engine.dispose()


def test_postgresql_offline_migration_sql() -> None:
    cfg = _alembic_cfg("postgresql+psycopg://openrift:pass@localhost:5432/openrift")
    buf = io.StringIO()
    with redirect_stdout(buf):
        command.upgrade(cfg, "head", sql=True)
    sql_out = buf.getvalue()
    for tbl in (
        "system_metadata",
        "users",
        "auth_sessions",
        "workspaces",
        "memberships",
        "audit_events",
        "projects",
        "project_assessments",
        "plan_revisions",
        "plan_requirements",
        "plan_milestones",
        "plan_tasks",
        "plan_risks",
        "agent_definitions",
        "skill_definitions",
        "tool_definitions",
        "kg_edges",
        "memory_entries",
        "pori_jobs",
        "monitor_targets",
        "incidents",
        "incident_events",
        "incident_evidence",
        "incident_diagnoses",
        "recovery_proposals",
    ):
        assert f"CREATE TABLE {tbl}" in sql_out
    assert "alembic_version" in sql_out
