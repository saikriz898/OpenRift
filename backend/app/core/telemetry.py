"""OpenTelemetry instrumentation hooks for OpenRift backend."""

from __future__ import annotations

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider


def configure_telemetry(service_name: str, enabled: bool = True) -> trace.Tracer:
    """Initialize OpenTelemetry TracerProvider safely without requiring external collectors."""
    if not enabled:
        return trace.get_tracer(service_name)

    if isinstance(trace.get_tracer_provider(), trace.ProxyTracerProvider):
        provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
        trace.set_tracer_provider(provider)
    return trace.get_tracer(service_name)


def get_current_trace_id() -> str:
    """Return active OpenTelemetry trace ID as 32-char hex or empty string."""
    span = trace.get_current_span()
    ctx = span.get_span_context()
    if ctx and ctx.is_valid:
        return format(ctx.trace_id, "032x")
    return ""
