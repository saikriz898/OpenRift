"""Typed Pydantic models matching OpenRift OpenAPI 3.1 contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel


class HealthStatus(BaseModel):
    status: str
    service: str
    version: str


class Workspace(BaseModel):
    id: str
    slug: str
    name: str
    role: str
    is_local_default: bool


class Project(BaseModel):
    id: str
    workspace_id: str
    slug: str
    name: str
    mode: str
    primary_domain: str
    playbook_id: str
    status: str
    created_at: datetime


class PlanDetail(BaseModel):
    id: str
    project_id: str
    version_number: int
    status: str
    is_immutable: bool
    content_digest: str
    architecture_summary: str
    test_strategy: list[str]
    uncertainty_notes: list[str]
    requirements: list[dict[str, str]]
    milestones: list[dict[str, Any]]
    tasks: list[dict[str, Any]]
    risks: list[dict[str, str]]
