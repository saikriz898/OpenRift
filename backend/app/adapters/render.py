"""Read-only Render API v1 diagnostics adapter (Phase 8; no mutating/PORI ops)."""

from __future__ import annotations

from typing import Any

import httpx

from app.adapters.base import AdapterCapabilityMatrix, AdapterDiagnosticError

RENDER_CAPABILITY_MATRIX = AdapterCapabilityMatrix(
    provider="render",
    phase_scope="Phase 8 Read-Only Diagnostics",
    auth_scheme="Authorization: Bearer <RENDER_API_KEY>",
    required_scopes=("read-only service/deploy/log access via Render API Key",),
    read_only_operations=(
        "list_services",
        "get_service",
        "list_deploys",
        "get_logs",
        "health_check",
    ),
    unsupported_operations=(
        "trigger_deploy (deferred to Phase 9 PORI)",
        "rollback_deploy (deferred to Phase 9 PORI)",
        "restart_service (deferred to Phase 9 PORI)",
        "suspend_resume_service (deferred to Phase 9 PORI)",
    ),
    rate_limits={
        "general_get": "400 requests/min",
        "logs": "30 requests/min (max 6,000 log lines/60s per instance)",
        "headers": "RatELimit-Limit, RateLimit-Remaining, RateLimit-Reset",
    },
    limitations=(
        "Render API keys are account-scoped; restrict usage to read-only endpoints in Phase 8.",
        "Live Render API calls require a valid owner-supplied RENDER_API_KEY.",
    ),
)


class RenderAdapter:
    """Read-only Render REST API v1 diagnostics client."""

    BASE_URL = "https://api.render.com/v1"

    def __init__(
        self,
        api_key: str,
        *,
        client: httpx.Client | None = None,
        timeout: float = 15.0,
    ) -> None:
        if not api_key.strip():
            raise ValueError("Render API key is required.")
        self._headers = {
            "Authorization": f"Bearer {api_key.strip()}",
            "Accept": "application/json",
        }
        self._client = client or httpx.Client(base_url=self.BASE_URL, timeout=timeout)

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        resp = self._client.get(path, headers=self._headers, params=params)
        if resp.status_code >= 400:
            raise AdapterDiagnosticError("render", resp.status_code, "Provider request failed.")
        return resp.json()

    def list_services(self, limit: int = 20) -> list[dict[str, Any]]:
        data = self._get("/services", params={"limit": max(1, min(limit, 100))})
        return list(data) if isinstance(data, list) else []

    def list_deploys(self, service_id: str, limit: int = 10) -> list[dict[str, Any]]:
        data = self._get(
            f"/services/{service_id}/deploys", params={"limit": max(1, min(limit, 50))}
        )
        return list(data) if isinstance(data, list) else []

    def get_logs(self, owner_id: str, resource_id: str, limit: int = 50) -> dict[str, Any]:
        data = self._get(
            "/logs",
            params={"ownerId": owner_id, "resource": resource_id, "limit": max(1, min(limit, 100))},
        )
        return dict(data) if isinstance(data, dict) else {"logs": data}
