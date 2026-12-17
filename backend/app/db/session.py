"""SQLAlchemy 2.x engine and session factory supporting SQLite and PostgreSQL."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings


def normalize_database_url(url: str) -> str:
    """Normalize standard Neon/PostgreSQL URLs to use the installed psycopg v3 driver."""
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


def build_engine(settings: Settings) -> Engine:
    """Create a SQLAlchemy 2.x engine configured for SQLite or PostgreSQL."""
    connect_args: dict[str, Any] = {}
    if settings.database_mode == "sqlite":
        connect_args["check_same_thread"] = False

    return create_engine(
        normalize_database_url(settings.database_url),
        echo=settings.database_echo,
        pool_pre_ping=True,
        connect_args=connect_args,
    )


def build_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a session factory bound to the given engine."""
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def check_database_readiness(engine: Engine) -> bool:
    """Execute a lightweight SELECT 1 probe to verify database connectivity."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def get_db_session(session_factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    """Yield a database session and ensure closure."""
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
