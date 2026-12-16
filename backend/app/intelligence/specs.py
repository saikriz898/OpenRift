"""Canonical 29-field AgentSpec, 9-state lifecycle, SkillSpec, and ToolSpec models."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, model_validator


class AgentCategory(StrEnum):
    """Four canonical OpenRift agent categories."""

    ORCHESTRATOR = "orchestrator"
    SPECIALIST = "specialist"
    REVIEWER = "reviewer"
    VERIFIER = "verifier"


class LifecycleStatus(StrEnum):
    """Nine-state agent lifecycle."""

    DISCOVERED = "DISCOVERED"
    DESIGNED = "DESIGNED"
    REGISTERED = "REGISTERED"
    VALIDATED = "VALIDATED"
    APPROVED = "APPROVED"
    ACTIVE = "ACTIVE"
    MONITORED = "MONITORED"
    UPDATED = "UPDATED"
    DEPRECATED = "DEPRECATED"


class ToolCategory(StrEnum):
    """Least-privilege tool classification."""

    LOCAL_READ_ONLY = "local_read_only"
    LOCAL_WRITE = "local_write"
    EXECUTION = "execution"
    EXTERNAL_READ_ONLY = "external_read_only"
    EXTERNAL_WRITE = "external_write"
    ADMIN = "admin"


class AgentToolsConfig(BaseModel):
    """Explicit tool allow-list separated by capability class."""

    read_only: list[str] = Field(default_factory=list)
    write_capable: list[str] = Field(default_factory=list)
    execution: list[str] = Field(default_factory=list)

    def all_authorized(self) -> set[str]:
        return set(self.read_only) | set(self.write_capable) | set(self.execution)


class AgentSpec(BaseModel):
    """Canonical 29-field OpenRift Agent Specification (Pydantic v2)."""

    agent_id: str = Field(pattern=r"^[a-z0-9-]+$")
    name: str = Field(min_length=2, max_length=120)
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    category: AgentCategory
    department: str
    role: str
    mission: str
    responsibilities: list[str] = Field(min_length=1)
    expertise: list[str] = Field(min_length=1)
    skills: list[str] = Field(default_factory=list)
    inputs: dict[str, list[str]]
    outputs: dict[str, str]
    tools: AgentToolsConfig
    permission_scope: dict[str, Any]
    workflow: dict[str, list[str]]
    dependencies: dict[str, list[str]]
    handoffs: dict[str, list[str]]
    context_requirements: dict[str, Any]
    verification: dict[str, list[str]]
    evaluation: dict[str, Any]
    failure_handling: dict[str, Any]
    escalation: dict[str, str]
    security_constraints: dict[str, bool]
    resource_limits: dict[str, float | int]
    observability: dict[str, bool]
    limitations: list[str] = Field(min_length=1)
    provenance: dict[str, Any]
    maturity: str
    lifecycle_status: LifecycleStatus
    documentation: str

    @model_validator(mode="after")
    def validate_category_boundaries(self) -> AgentSpec:
        """Enforce least privilege: reviewers/orchestrators cannot hold write_capable tools."""
        if self.category in (AgentCategory.REVIEWER, AgentCategory.ORCHESTRATOR):
            if self.tools.write_capable:
                raise ValueError(
                    f"Agent category '{self.category.value}' cannot hold write_capable tools."
                )
        if self.category == AgentCategory.REVIEWER and self.tools.execution:
            raise ValueError("Reviewer agents cannot hold execution tools.")
        return self


class SkillSpec(BaseModel):
    """Reusable, selectively activated skill specification."""

    skill_id: str = Field(pattern=r"^[a-z0-9:-]+$")
    name: str
    description: str
    domain: str
    inputs: list[str]
    outputs: list[str]
    preconditions: list[str]
    procedure: list[str]
    required_tools: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    verification_criteria: list[str]
    provenance: str
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    maturity_status: str = "APPROVED"


class ToolSpec(BaseModel):
    """Least-privilege Tool Registry specification."""

    tool_id: str = Field(pattern=r"^[a-z0-9._-]+$")
    name: str
    purpose: str
    provider: str
    category: ToolCategory
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    permissions: list[str]
    auth_requirements: str
    security_classification: str
    requires_approval: bool = False
    rate_limits: str = "60/min"
    compatibility: list[str] = Field(default_factory=list)
    verification_status: str = "VERIFIED"
