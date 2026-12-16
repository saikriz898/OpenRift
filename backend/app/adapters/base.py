"""Base contracts and capability matrices for read-only deployment adapters."""

from __future__ import annotations

from dataclasses import dataclass


class AdapterDiagnosticError(RuntimeError):
    """Raised when a provider API diagnostic request fails safely without leaking tokens."""

    def __init__(self, provider: str, status_code: int, message: str) -> None:
        self.provider = provider
        self.status_code = status_code
        super().__init__(f"[{provider}] HTTP {status_code}: {message}")


@dataclass(frozen=True)
class AdapterCapabilityMatrix:
    """Explicit provider capability matrix separating read-only from deferred write ops."""

    provider: str
    phase_scope: str
    auth_scheme: str
    required_scopes: tuple[str, ...]
    read_only_operations: tuple[str, ...]
    unsupported_operations: tuple[str, ...]
    rate_limits: dict[str, str]
    limitations: tuple[str, ...]
