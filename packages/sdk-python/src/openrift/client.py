"""Typed synchronous client for the OpenRift V1.0 REST API."""

from __future__ import annotations

from typing import Any

import httpx

from openrift.exceptions import (
    OpenRiftApiError,
    OpenRiftAuthError,
    OpenRiftConflictError,
    OpenRiftNotFoundError,
)
from openrift.models import HealthStatus, PlanDetail, Project, Workspace


class OpenRiftClient:
    """Synchronous client for OpenRift REST APIs."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8000",
        token: str | None = None,
        timeout: float = 30.0,
        client: httpx.Client | None = None,
    ) -> None:
        headers: dict[str, str] = {"Accept": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self._owns_client = client is None
        self._client = client or httpx.Client(
            base_url=base_url.rstrip("/"), headers=headers, timeout=timeout
        )

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        resp = self._client.request(method, path, **kwargs)
        if resp.status_code >= 400:
            code = f"http_{resp.status_code}"
            msg = resp.text
            try:
                body = resp.json()
                if "error" in body and isinstance(body["error"], dict):
                    code = str(body["error"].get("code", code))
                    msg = str(body["error"].get("message", msg))
            except (ValueError, KeyError, TypeError):
                msg = resp.text or msg
            if resp.status_code in (401, 403):
                raise OpenRiftAuthError(resp.status_code, code, msg)
            if resp.status_code == 404:
                raise OpenRiftNotFoundError(resp.status_code, code, msg)
            if resp.status_code == 409:
                raise OpenRiftConflictError(resp.status_code, code, msg)
            raise OpenRiftApiError(resp.status_code, code, msg)
        if resp.status_code == 204:
            return None
        return resp.json()

    def healthz(self) -> HealthStatus:
        return HealthStatus.model_validate(self._request("GET", "/healthz"))

    def list_workspaces(self) -> list[Workspace]:
        data = self._request("GET", "/api/v1/workspaces")
        return [Workspace.model_validate(item) for item in data]

    def create_project(
        self,
        workspace_id: str,
        *,
        slug: str,
        name: str,
        mode: str,
        primary_domain: str,
        summary: str,
    ) -> Project:
        data = self._request(
            "POST",
            f"/api/v1/workspaces/{workspace_id}/projects",
            json={
                "slug": slug,
                "name": name,
                "mode": mode,
                "primary_domain": primary_domain,
                "summary": summary,
            },
        )
        return Project.model_validate(data)

    def list_projects(
        self,
        workspace_id: str,
        *,
        limit: int = 20,
        offset: int = 0,
        mode: str | None = None,
    ) -> list[Project]:
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if mode is not None:
            params["mode"] = mode
        data = self._request("GET", f"/api/v1/workspaces/{workspace_id}/projects", params=params)
        return [Project.model_validate(item) for item in data]

    def generate_plan(self, workspace_id: str, project_id: str) -> PlanDetail:
        data = self._request(
            "POST", f"/api/v1/workspaces/{workspace_id}/projects/{project_id}/plans", json={}
        )
        return PlanDetail.model_validate(data)

    def approve_plan(
        self,
        workspace_id: str,
        project_id: str,
        revision_id: str,
        *,
        content_digest: str,
        approval_note: str = "",
    ) -> PlanDetail:
        data = self._request(
            "POST",
            f"/api/v1/workspaces/{workspace_id}/projects/{project_id}/plans/{revision_id}/approve",
            json={"content_digest": content_digest, "approval_note": approval_note},
        )
        return PlanDetail.model_validate(data)

    def analyze_project(
        self,
        workspace_id: str,
        project_id: str,
        *,
        proposed_change: str = "",
    ) -> dict[str, Any]:
        res: dict[str, Any] = self._request(
            "POST",
            f"/api/v1/workspaces/{workspace_id}/intelligence/projects/{project_id}/analyze",
            json={"proposed_change": proposed_change},
        )
        return res

    def list_agents(
        self,
        workspace_id: str,
        *,
        category: str | None = None,
    ) -> list[dict[str, Any]]:
        params = {"category": category} if category else None
        res: list[dict[str, Any]] = self._request(
            "GET", f"/api/v1/workspaces/{workspace_id}/intelligence/agents", params=params
        )
        return res

    def list_memory(
        self,
        workspace_id: str,
        project_id: str,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        res: list[dict[str, Any]] = self._request(
            "GET",
            f"/api/v1/workspaces/{workspace_id}/intelligence/projects/{project_id}/memory",
            params={"limit": limit, "offset": offset},
        )
        return res
