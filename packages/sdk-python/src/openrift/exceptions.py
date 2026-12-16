"""Typed exceptions for the OpenRift Python SDK."""

from __future__ import annotations


class OpenRiftApiError(Exception):
    """Base error raised when an OpenRift API call fails."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(f"[{status_code}] {code}: {message}")


class OpenRiftAuthError(OpenRiftApiError):
    """Raised on 401/403 authentication or authorization failures."""


class OpenRiftNotFoundError(OpenRiftApiError):
    """Raised on 404 Not Found."""


class OpenRiftConflictError(OpenRiftApiError):
    """Raised on 409 Conflict (e.g., immutable baseline mutation)."""
