"""Typed configuration and environment validation for OpenRift backend."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings validated at startup."""

    model_config = SettingsConfigDict(
        env_prefix="OPENRIFT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "OpenRift"
    app_version: str = "0.1.0"
    environment: Literal["local", "development", "staging", "production"] = "local"
    debug: bool = False

    # Safe localhost-only default for local-first mode
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)

    # Database configuration: SQLite local-first default, PostgreSQL for hosted
    database_mode: Literal["sqlite", "postgresql"] = "sqlite"
    database_url: str = "sqlite:///./openrift_local.db"
    database_echo: bool = False

    # Logging and OpenTelemetry
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    otel_enabled: bool = True
    otel_service_name: str = "openrift-backend"

    @model_validator(mode="after")
    def validate_database_and_security(self) -> Settings:
        """Validate database URL matches mode and hosted environments do not use SQLite."""
        url_lower = self.database_url.lower()
        if self.database_mode == "sqlite" and not url_lower.startswith("sqlite"):
            raise ValueError("database_mode='sqlite' requires a sqlite:// database_url.")
        if self.database_mode == "postgresql" and not (
            url_lower.startswith("postgresql://") or url_lower.startswith("postgresql+psycopg://")
        ):
            raise ValueError(
                "database_mode='postgresql' requires a postgresql:// or postgresql+psycopg:// URL."
            )
        if self.environment in ("staging", "production") and self.database_mode == "sqlite":
            raise ValueError(
                f"database_mode='sqlite' is not permitted in environment='{self.environment}'."
            )
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
