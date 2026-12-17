"""Read-only Vercel REST API diagnostics adapter (Phase 8; no mutating/PORI ops)."""

from __future__ import annotations

from typing import Any

import httpx

from app.adapters.base import AdapterCapabilityMatrix, AdapterDiagnosticError

VERCEL_CAPABILITY_MATRIX = AdapterCapabilityMatrix(
    provider="vercel",
    phase_scope="Phase 8 Read-Only Diagnostics",
    auth_scheme="Authorization: Bearer <VERCEL_TOKEN> (optional ?teamId=)",
    required_scopes=("read:project", "read:deployment", "read:logs"),
    read_only_operations=(
        "list_projects",
        "list_deployments",
        "get_runtime_logs",
        "health_check",
    ),
    unsupported_operations=(
        "create_deployment (deferred to Phase 9 PORI)",
        "promote_deployment (deferred to Phase 9 PORI)",
        "rollback_deployment (deferred to Phase 9 PORI)",
    ),
    rate_limits={
        "general_read": "Plan-dependent (up to ~1,200 requests/min on team plans)",
        "headers": "X-RateLimit-Limit, X-RateLimit-Remaining, X-RateLimit-Reset",
    },
    limitations=(
        "Team-scoped resources require explicit teamId parameter.",
        "Live Vercel API calls require a valid owner-supplied VERCEL_TOKEN.",
    ),
)


class VercelAdapter:
    """Read-only Vercel REST API diagnostics client."""

    BASE_URL = "https://api.vercel.com"

    def __init__(
        self,
        token: str,
        *,
        team_id: str | None = None,
        client: httpx.Client | None = None,
        timeout: float = 15.0,
    ) -> None:
        if not token.strip():
            raise ValueError("Vercel token is required.")
        self._team_id = team_id
        self._headers = {
            "Authorization": f"Bearer {token.strip()}",
            "Accept": "application/json",
        }
        self._client = client or httpx.Client(base_url=self.BASE_URL, timeout=timeout)

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        merged = dict(params or {})
        if self._team_id:
            merged["teamId"] = self._team_id
        resp = self._client.get(path, headers=self._headers, params=merged)
        if resp.status_code >= 400:
            raise AdapterDiagnosticError("vercel", resp.status_code, "Provider request failed.")
        return resp.json()

    def list_projects(self, limit: int = 20) -> dict[str, Any]:
        data = self._get("/v9/projects", params={"limit": max(1, min(limit, 100))})
        return dict(data) if isinstance(data, dict) else {"projects": data}

    def list_deployments(self, project_id: str, limit: int = 10) -> dict[str, Any]:
        data = self._get(
            "/v6/deployments",
            params={"projectId": project_id, "limit": max(1, min(limit, 100))},
        )
        return dict(data) if isinstance(data, dict) else {"deployments": data}

    def get_runtime_logs(self, project_id: str, deployment_id: str) -> Any:
        return self._get(f"/v1/projects/{project_id}/deployments/{deployment_id}/runtime-logs")
