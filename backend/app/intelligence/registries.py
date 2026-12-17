"""Lean 12-agent V1.0 registry, Skill Registry, Tool Registry, and permission enforcement."""

from __future__ import annotations

import json
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AgentDefinition, SkillDefinition, ToolDefinition
from app.intelligence.specs import (
    AgentCategory,
    AgentSpec,
    AgentToolsConfig,
    LifecycleStatus,
    SkillSpec,
    ToolCategory,
    ToolSpec,
)


def _make_agent(
    agent_id: str,
    name: str,
    category: AgentCategory,
    department: str,
    role: str,
    mission: str,
    expertise: list[str],
    skills: list[str],
    tools: AgentToolsConfig,
) -> AgentSpec:
    return AgentSpec(
        agent_id=agent_id,
        name=name,
        version="1.0.0",
        category=category,
        department=department,
        role=role,
        mission=mission,
        responsibilities=[mission],
        expertise=expertise,
        skills=skills,
        inputs={"required": ["task_spec"], "optional": ["egm_context"]},
        outputs={"schema_ref": f"schemas/agents/{agent_id}.v1.json"},
        tools=tools,
        permission_scope={"workspace_isolated": True, "allow_shell": False},
        workflow={"steps": ["inspect_context", "execute_scoped", "emit_evidence"]},
        dependencies={"agents": ["pia-engineering-orchestrator"]},
        handoffs={"accepts_from": ["pia-engineering-orchestrator"], "hands_off_to": []},
        context_requirements={"max_input_tokens": 32000},
        verification={"required_checks": ["schema_validation"]},
        evaluation={"min_accuracy": 0.90},
        failure_handling={"max_retries": 2},
        escalation={"on_blocked": "pia-engineering-orchestrator"},
        security_constraints={"treat_repo_as_untrusted": True, "redact_secrets": True},
        resource_limits={"timeout_seconds": 300, "max_tool_calls": 40, "max_cost_usd": 1.5},
        observability={"emit_otel_spans": True, "audit_all_tool_calls": True},
        limitations=["Cannot bypass runtime RBAC or self-approve consequential changes."],
        provenance={"origin": "openrift-native"},
        maturity="REGISTERED",
        lifecycle_status=LifecycleStatus.REGISTERED,
        documentation=f"docs/agents/{agent_id}.md",
    )


DEFAULT_12_AGENTS: tuple[AgentSpec, ...] = (
    # 2 Orchestrators
    _make_agent(
        "upbi-planning-orchestrator",
        "UPBI Planning Orchestrator",
        AgentCategory.ORCHESTRATOR,
        "planning",
        "Project Intake & Planning Coordinator",
        "Coordinate intake, 4 planning modes, and domain-adaptive UPBI baselines.",
        ["UPBI", "PPI", "Domain Playbooks"],
        ["skill:upbi-intake"],
        AgentToolsConfig(read_only=["repo.read_file", "plan.read"]),
    ),
    _make_agent(
        "pia-engineering-orchestrator",
        "PIA Engineering Orchestrator",
        AgentCategory.ORCHESTRATOR,
        "orchestration",
        "Project Intelligence Architect",
        "Coordinate specialist delegation, context budgets, and reviewer/verifier gates.",
        ["PIA", "Delegation", "Context Budgeting"],
        ["skill:pia-delegation"],
        AgentToolsConfig(read_only=["repo.read_file", "plan.read", "kg.query"]),
    ),
    # 6 Specialists
    _make_agent(
        "system-architecture-specialist",
        "System Architecture Specialist",
        AgentCategory.SPECIALIST,
        "architecture",
        "System & Software Design Engineer",
        "Design system boundaries, ADRs, and integration topologies (SDI).",
        ["SDI", "Distributed Systems", "ADRs"],
        ["skill:sdi-architecture-review"],
        AgentToolsConfig(read_only=["repo.read_file", "kg.query"]),
    ),
    _make_agent(
        "backend-api-database-specialist",
        "Backend, API & Database Specialist",
        AgentCategory.SPECIALIST,
        "backend-and-data",
        "FastAPI, OpenAPI & Relational Data Engineer",
        "Design and guide FastAPI services, SQLAlchemy models, and Alembic migrations (SEI/EBG).",
        ["FastAPI", "SQLAlchemy", "PostgreSQL", "SQLite"],
        ["skill:sei-backend-build"],
        AgentToolsConfig(
            read_only=["repo.read_file", "db.inspect_schema"],
            write_capable=["repo.edit_file"],
            execution=["test.run_pytest"],
        ),
    ),
    _make_agent(
        "frontend-uiux-specialist",
        "Frontend & UI/UX Specialist",
        AgentCategory.SPECIALIST,
        "frontend-and-design",
        "Next.js, React & Accessibility Engineer",
        "Design responsive, WCAG 2.2 compliant interfaces and design tokens.",
        ["Next.js", "TypeScript", "WCAG 2.2"],
        ["skill:uiux-contrast-audit"],
        AgentToolsConfig(
            read_only=["repo.read_file", "uiux.check_contrast"],
            write_capable=["repo.edit_file"],
        ),
    ),
    _make_agent(
        "ai-engineering-specialist",
        "AI Engineering Specialist",
        AgentCategory.SPECIALIST,
        "ai-engineering",
        "AI Systems, RAG & Evaluation Engineer",
        "Design structured AI workflows, eval harnesses, and safety guardrails (AEI).",
        ["AEI", "LLM Evals", "RAG", "MCP"],
        ["skill:aei-eval-design"],
        AgentToolsConfig(read_only=["repo.read_file", "kg.query"]),
    ),
    _make_agent(
        "platform-devops-specialist",
        "Platform & DevOps Specialist",
        AgentCategory.SPECIALIST,
        "platform-operations",
        "CI/CD & Cloud Deployment Engineer",
        "Design CI pipelines, Render/Vercel topologies, and rollback procedures.",
        ["GitHub Actions", "Render", "Vercel"],
        ["skill:platform-ci-audit"],
        AgentToolsConfig(read_only=["repo.read_file", "render.get_service_status"]),
    ),
    _make_agent(
        "pori-operations-specialist",
        "PORI Operations Specialist",
        AgentCategory.SPECIALIST,
        "pori",
        "Production Operations & Recovery Engineer",
        "Correlate incidents, gather evidence, and propose L1/L2/L3 recovery plans.",
        ["PORI", "Incident Diagnosis", "Idempotency"],
        ["skill:pori-triage"],
        AgentToolsConfig(
            read_only=["render.get_service_status"],
            write_capable=[],
        ),
    ),
    # 2 Reviewers (strictly read-only)
    _make_agent(
        "architecture-code-reviewer",
        "Architecture & Code Reviewer",
        AgentCategory.REVIEWER,
        "review",
        "Independent Design & Code Quality Reviewer",
        "Independently review architecture, modularity, and change impact.",
        ["Code Review", "Change Impact", "Modularity"],
        ["skill:sei-change-impact"],
        AgentToolsConfig(read_only=["repo.read_file", "kg.query"]),
    ),
    _make_agent(
        "security-privacy-reviewer",
        "Security & Privacy Reviewer",
        AgentCategory.REVIEWER,
        "security",
        "Independent Security, RBAC & License Reviewer",
        "Verify threat mitigations, tenant isolation, secret redaction, and licenses.",
        ["Security Review", "RBAC", "License Compliance"],
        ["skill:sec-threat-review"],
        AgentToolsConfig(read_only=["repo.read_file", "kg.query"]),
    ),
    # 2 Verifiers
    _make_agent(
        "qa-evidence-verifier",
        "QA & Evidence Verifier",
        AgentCategory.VERIFIER,
        "verification",
        "Independent Test & Evidence Verifier",
        "Verify tests, contract conformance, and requirement traceability.",
        ["Testing", "Traceability", "Contract Verification"],
        ["skill:qa-evidence-check"],
        AgentToolsConfig(read_only=["repo.read_file"], execution=["test.run_pytest"]),
    ),
    _make_agent(
        "pori-recovery-verifier",
        "PORI Recovery Verifier",
        AgentCategory.VERIFIER,
        "pori",
        "Independent Post-Recovery Health Verifier",
        "Independently verify SLO restoration after PORI recovery actions.",
        ["PORI", "Health Verification", "SLO"],
        ["skill:pori-verify-health"],
        AgentToolsConfig(read_only=["render.get_service_status"]),
    ),
)

DEFAULT_SKILLS: tuple[SkillSpec, ...] = (
    SkillSpec(
        skill_id="skill:upbi-intake",
        name="UPBI Project Intake",
        description="Classify mode/domain and separate facts from assumptions.",
        domain="planning",
        inputs=["project_summary"],
        outputs=["assessment"],
        preconditions=["workspace_authorized"],
        procedure=["Classify mode", "Select DomainPlaybook", "Record unknowns"],
        required_tools=["repo.read_file", "plan.read"],
        permissions=["plan:write"],
        verification_criteria=["Epistemic separation present"],
        provenance="openrift-native",
        version="1.0.0",
    ),
    SkillSpec(
        skill_id="skill:sei-backend-build",
        name="SEI Backend Build Guidance",
        description="Guide FastAPI + SQLAlchemy modular monolith changes.",
        domain="backend-and-data",
        inputs=["plan_task"],
        outputs=["build_guidance"],
        preconditions=["approved_baseline_or_draft"],
        procedure=["Inspect schema", "Design contract", "Run pytest"],
        required_tools=["repo.read_file", "db.inspect_schema", "test.run_pytest"],
        permissions=["plan:read"],
        verification_criteria=["pytest passes"],
        provenance="openrift-native",
        version="1.0.0",
    ),
    SkillSpec(
        skill_id="skill:sec-threat-review",
        name="Security Threat & Isolation Review",
        description="Read-only threat model and tenant-isolation review.",
        domain="security",
        inputs=["target_diff"],
        outputs=["security_findings"],
        preconditions=["read_only_scope"],
        procedure=["Check RBAC", "Check secret redaction", "Emit findings"],
        required_tools=["repo.read_file"],
        permissions=["plan:read"],
        verification_criteria=["Zero high-risk gaps"],
        provenance="openrift-native",
        version="1.0.0",
    ),
)

DEFAULT_TOOLS: tuple[ToolSpec, ...] = (
    ToolSpec(
        tool_id="repo.read_file",
        name="Read Repository File",
        purpose="Read workspace-bounded source or doc files.",
        provider="openrift-local",
        category=ToolCategory.LOCAL_READ_ONLY,
        input_schema={"path": "string"},
        output_schema={"content": "string"},
        permissions=["plan:read"],
        auth_requirements="workspace_membership",
        security_classification="low",
        requires_approval=False,
    ),
    ToolSpec(
        tool_id="repo.edit_file",
        name="Edit Repository File",
        purpose="Modify workspace-bounded file after authorization.",
        provider="openrift-local",
        category=ToolCategory.LOCAL_WRITE,
        input_schema={"path": "string", "diff": "string"},
        output_schema={"applied": "boolean"},
        permissions=["plan:write"],
        auth_requirements="workspace_membership",
        security_classification="high",
        requires_approval=True,
    ),
    ToolSpec(
        tool_id="db.inspect_schema",
        name="Inspect DB Schema",
        purpose="Read-only inspection of relational schema metadata.",
        provider="openrift-local",
        category=ToolCategory.LOCAL_READ_ONLY,
        input_schema={},
        output_schema={"tables": "array"},
        permissions=["plan:read"],
        auth_requirements="workspace_membership",
        security_classification="low",
        requires_approval=False,
    ),
    ToolSpec(
        tool_id="plan.read",
        name="Read UPBI Plan",
        purpose="Read workspace-scoped UPBI assessments and plans.",
        provider="openrift-local",
        category=ToolCategory.LOCAL_READ_ONLY,
        input_schema={"project_id": "string"},
        output_schema={"plan": "object"},
        permissions=["plan:read"],
        auth_requirements="workspace_membership",
        security_classification="low",
        requires_approval=False,
    ),
    ToolSpec(
        tool_id="kg.query",
        name="Query Knowledge Graph",
        purpose="Read relational kg_edges within workspace.",
        provider="openrift-local",
        category=ToolCategory.LOCAL_READ_ONLY,
        input_schema={"source_id": "string"},
        output_schema={"edges": "array"},
        permissions=["plan:read"],
        auth_requirements="workspace_membership",
        security_classification="low",
        requires_approval=False,
    ),
    ToolSpec(
        tool_id="test.run_pytest",
        name="Run Pytest Suite",
        purpose="Execute isolated test suite.",
        provider="openrift-local",
        category=ToolCategory.EXECUTION,
        input_schema={"target": "string"},
        output_schema={"passed": "boolean"},
        permissions=["plan:read"],
        auth_requirements="workspace_membership",
        security_classification="medium",
        requires_approval=False,
    ),
    ToolSpec(
        tool_id="uiux.check_contrast",
        name="Check WCAG Contrast",
        purpose="Static color contrast verification.",
        provider="openrift-local",
        category=ToolCategory.LOCAL_READ_ONLY,
        input_schema={"fg": "string", "bg": "string"},
        output_schema={"ratio": "number"},
        permissions=["plan:read"],
        auth_requirements="workspace_membership",
        security_classification="low",
        requires_approval=False,
    ),
    ToolSpec(
        tool_id="render.get_service_status",
        name="Get Render Service Status",
        purpose="Read-only Render service health check.",
        provider="render",
        category=ToolCategory.EXTERNAL_READ_ONLY,
        input_schema={"service_id": "string"},
        output_schema={"status": "string"},
        permissions=["plan:read"],
        auth_requirements="provider_token",
        security_classification="low",
        requires_approval=False,
    ),
)


def seed_default_registries(db: Session) -> None:
    """Idempotently register the lean 12-agent V1.0 set, skills, and tools."""
    for agent in DEFAULT_12_AGENTS:
        exists = db.execute(
            select(AgentDefinition).where(
                AgentDefinition.agent_id == agent.agent_id,
                AgentDefinition.version == agent.version,
            )
        ).scalar_one_or_none()
        if exists is None:
            db.add(
                AgentDefinition(
                    agent_id=agent.agent_id,
                    version=agent.version,
                    category=agent.category.value,
                    lifecycle_status=agent.lifecycle_status.value,
                    spec_json=agent.model_dump_json(),
                )
            )

    for skill in DEFAULT_SKILLS:
        exists_s = db.execute(
            select(SkillDefinition).where(
                SkillDefinition.skill_id == skill.skill_id,
                SkillDefinition.version == skill.version,
            )
        ).scalar_one_or_none()
        if exists_s is None:
            db.add(
                SkillDefinition(
                    skill_id=skill.skill_id,
                    version=skill.version,
                    domain=skill.domain,
                    maturity_status=skill.maturity_status,
                    spec_json=skill.model_dump_json(),
                )
            )

    for tool in DEFAULT_TOOLS:
        exists_t = db.execute(
            select(ToolDefinition).where(ToolDefinition.tool_id == tool.tool_id)
        ).scalar_one_or_none()
        if exists_t is None:
            db.add(
                ToolDefinition(
                    tool_id=tool.tool_id,
                    provider=tool.provider,
                    category=tool.category.value,
                    requires_approval=tool.requires_approval,
                    verification_status=tool.verification_status,
                    spec_json=tool.model_dump_json(),
                )
            )
    db.commit()


def select_skills_for_agent(
    db: Session,
    *,
    agent: AgentSpec,
    domain: str | None = None,
) -> list[SkillSpec]:
    """Selectively activate only skills whose required_tools are authorized for the agent."""
    stmt = select(SkillDefinition).where(
        SkillDefinition.maturity_status.in_(["APPROVED", "ACTIVE"])
    )
    if domain:
        stmt = stmt.where(SkillDefinition.domain == domain)
    rows = db.execute(stmt).scalars().all()
    authorized_tools = agent.tools.all_authorized()
    matched: list[SkillSpec] = []
    for row in rows:
        spec = SkillSpec.model_validate_json(row.spec_json)
        if set(spec.required_tools).issubset(authorized_tools):
            matched.append(spec)
    return matched


@dataclass(frozen=True)
class ToolAuthorizationResult:
    allowed: bool
    requires_human_approval: bool
    reason: str


def authorize_tool_call(
    db: Session,
    *,
    agent: AgentSpec,
    tool_id: str,
) -> ToolAuthorizationResult:
    """Enforce runtime least-privilege tool allow-list and approval boundary."""
    if tool_id not in agent.tools.all_authorized():
        return ToolAuthorizationResult(
            allowed=False,
            requires_human_approval=False,
            reason=f"Tool '{tool_id}' is not in agent '{agent.agent_id}' allow-list.",
        )
    row = db.execute(
        select(ToolDefinition).where(ToolDefinition.tool_id == tool_id)
    ).scalar_one_or_none()
    if row is None:
        return ToolAuthorizationResult(
            allowed=False,
            requires_human_approval=False,
            reason=f"Tool '{tool_id}' is not registered.",
        )
    data = json.loads(row.spec_json)
    return ToolAuthorizationResult(
        allowed=True,
        requires_human_approval=bool(data.get("requires_approval", False)),
        reason="Authorized by agent allow-list and Tool Registry.",
    )
