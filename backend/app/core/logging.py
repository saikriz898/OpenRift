"""Structured JSON logging with request/trace correlation and secret redaction."""

from __future__ import annotations

import contextvars
import json
import logging
import re
from datetime import UTC, datetime
from typing import Any

request_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")
trace_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("trace_id", default="-")

_SECRET_PATTERNS = [
    re.compile(r"(?i)(password|secret|token|api_key|authorization)\s*[:=]\s*['\"]?[^\s'\"]+"),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16})\b"),
    re.compile(r"postgresql(?:\+\w+)?://[^:\s]+:[^@\s]+@"),
]


def redact_secrets(text: str) -> str:
    """Redact credential-like patterns from log strings."""
    sanitized = text
    for pat in _SECRET_PATTERNS:
        sanitized = pat.sub("[REDACTED]", sanitized)
    return sanitized


class JsonFormatter(logging.Formatter):
    """Format log records as single-line JSON with correlation identifiers."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_secrets(record.getMessage()),
            "request_id": request_id_ctx.get(),
            "trace_id": trace_id_ctx.get(),
        }
        if record.exc_info:
            payload["exception"] = redact_secrets(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger with structured JSON output."""
    root = logging.getLogger()
    root.setLevel(level.upper())
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root.handlers.clear()
    root.addHandler(handler)
