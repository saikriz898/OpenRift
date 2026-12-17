"""SSRF validation for PORI health-probe URLs."""

from __future__ import annotations

import ipaddress
from urllib.parse import urlparse

_BLOCKED_HOSTS = frozenset({"localhost", "metadata.google.internal", "169.254.169.254"})


class SsrfValidationError(ValueError):
    """Raised when a monitoring target URL targets a private or unsafe endpoint."""


def validate_probe_url(url: str, *, allow_private: bool = False) -> str:
    """Validate HTTP(S) target URL against SSRF/metadata/private-network targets."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise SsrfValidationError("Monitor target URL must be valid http:// or https://.")

    host = parsed.hostname.lower()
    if allow_private:
        return url.strip()

    if host in _BLOCKED_HOSTS:
        raise SsrfValidationError(f"Blocked unsafe monitor host: {host}")

    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved:
            raise SsrfValidationError(f"Blocked non-public IP address: {host}")
    except ValueError:
        pass  # hostname, not raw IP

    return url.strip()
