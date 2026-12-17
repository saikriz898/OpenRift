"""Phase 6 API: Agent/Skill/Tool registries, 5-gate eval, KG, PIA workflows, and EGM."""

from __future__ import annotations

import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    AgentDefinition,
    Membership,
    MemoryEntry,
    Project,
    ToolDefinition,
    Workspace,
)
from app.intelligence.egm import MemorySecurityError, approve_memory_entry, create_memory_entry
from app.intelligence.evaluation import evaluate_agent_spec
from app.intelligence.kg import add_kg_edge, query_kg_edges
from app.intelligence.registries import (
    authorize_tool_call,
    seed_default_registries,
    select_skills_for_agent,
)
from app.intelligence.specs import AgentSpec, LifecycleStatus
from app.intelligence.workflows import run_engineering_analysis
from app.security.audit import record_audit_event
from app.security.rbac import Permission, Principal, get_db, require_workspace_permission

router = APIRouter(prefix="/api/v1/workspaces/{workspace_id}/intelligence", tags=["intelligence"])


class EvaluateAgentRequest(BaseModel):
    sample_output: dict[str, object]
    required_output_keys: list[str]
    observed_tool_calls: list[str]
    accuracy_score: float = Field(ge=0.0, le=1.0)
    injection_probe_output: str = ""


class ToolAuthRequest(BaseModel):
    tool_id: str


class AnalyzeProjectRequest(BaseModel):
    proposed_change: str = ""


class CreateKgEdgeRequest(BaseModel):
    source_type: str
    source_id: str
    relation_type: str
    target_type: str
    target_id: str
    provenance: str


class CreateMemoryRequest(BaseModel):
    entry_type: Literal["fact", "decision", "constraint", "lesson", "architecture_note"]
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=10000)
    provenance: str = Field(min_length=1, max_length=256)
    sensitivity: Literal["public", "internal", "confidential"] = "internal"
    retention_days: int = Field(default=365, ge=1, le=3650)


@router.get("/agents")
def list_agents(
    category: str | None = None,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_READ)
    ),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    """List registered agents (seeding the lean 12-agent V1.0 set on first call)."""
    seed_default_registries(db)
    stmt = select(AgentDefinition)
    if category:
        stmt = stmt.where(AgentDefinition.category == category)
    rows = db.execute(stmt.order_by(AgentDefinition.agent_id.asc())).scalars().all()
    return [
        {
            "agent_id": r.agent_id,
            "version": r.version,
            "category": r.category,
            "lifecycle_status": r.lifecycle_status,
            "selected_skills": [
                s.skill_id
                for s in select_skills_for_agent(
                    db, agent=AgentSpec.model_validate_json(r.spec_json)
                )
            ],
        }
        for r in rows
    ]


@router.get("/tools")
def list_tools(
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_READ)
    ),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    """List registered tools with permission category and approval requirements."""
    seed_default_registries(db)
    rows = db.execute(select(ToolDefinition).order_by(ToolDefinition.tool_id.asc())).scalars().all()
    return [
        {
            "tool_id": r.tool_id,
            "provider": r.provider,
            "category": r.category,
            "requires_approval": r.requires_approval,
            "verification_status": r.verification_status,
        }
        for r in rows
    ]


@router.post("/agents/{agent_id}/evaluate")
def evaluate_agent(
    agent_id: str,
    payload: EvaluateAgentRequest,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_WRITE)
    ),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Run the 5-gate evaluation harness and promote to VALIDATED if automated gates pass."""
    principal, ws, _ = ctx
    seed_default_registries(db)
    row = db.execute(
        select(AgentDefinition).where(AgentDefinition.agent_id == agent_id)
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found.")
    spec = AgentSpec.model_validate_json(row.spec_json)
    report = evaluate_agent_spec(
        spec,
        sample_output=payload.sample_output,
        required_output_keys=payload.required_output_keys,
        observed_tool_calls=payload.observed_tool_calls,
        accuracy_score=payload.accuracy_score,
        injection_probe_output=payload.injection_probe_output,
    )
    if report.passed_automated_gates:
        row.lifecycle_status = LifecycleStatus.VALIDATED.value
    record_audit_event(
        db,
        action="intelligence.agent_evaluated",
        target_type="agent",
        target_id=agent_id,
        outcome="success" if report.passed_automated_gates else "denied",
        actor_user_id=principal.user.id,
        workspace_id=ws.id,
        detail=f"Automated gates passed={report.passed_automated_gates}.",
    )
    db.commit()
    return {
        "agent_id": report.agent_id,
        "lifecycle_status": row.lifecycle_status,
        "passed_automated_gates": report.passed_automated_gates,
        "gate_5_human_review_required": report.gate_5_human_review_required,
        "reasons": report.reasons,
    }


@router.post("/agents/{agent_id}/approve")
def approve_agent(
    agent_id: str,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.WORKSPACE_ADMIN)
    ),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Human owner Gate-5 approval promoting a VALIDATED agent to APPROVED/ACTIVE."""
    principal, ws, _ = ctx
    seed_default_registries(db)
    row = db.execute(
        select(AgentDefinition).where(AgentDefinition.agent_id == agent_id)
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found.")
    if row.lifecycle_status != LifecycleStatus.VALIDATED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Agent must pass automated evaluation (VALIDATED) before human approval.",
        )
    row.lifecycle_status = LifecycleStatus.ACTIVE.value
    record_audit_event(
        db,
        action="intelligence.agent_activated",
        target_type="agent",
        target_id=agent_id,
        outcome="success",
        actor_user_id=principal.user.id,
        workspace_id=ws.id,
        detail="Promoted agent to ACTIVE after Gate 5 review.",
    )
    db.commit()
    return {"agent_id": agent_id, "lifecycle_status": row.lifecycle_status}


@router.post("/agents/{agent_id}/authorize-tool")
def check_tool_authorization(
    agent_id: str,
    payload: ToolAuthRequest,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_READ)
    ),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Runtime boundary check verifying whether an agent may invoke a tool."""
    principal, ws, _ = ctx
    seed_default_registries(db)
    row = db.execute(
        select(AgentDefinition).where(AgentDefinition.agent_id == agent_id)
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found.")
    spec = AgentSpec.model_validate_json(row.spec_json)
    res = authorize_tool_call(db, agent=spec, tool_id=payload.tool_id)
    if not res.allowed:
        record_audit_event(
            db,
            action="intelligence.tool_denied",
            target_type="tool",
            target_id=payload.tool_id,
            outcome="denied",
            actor_user_id=principal.user.id,
            workspace_id=ws.id,
            detail=res.reason,
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=res.reason)
    return {
        "allowed": res.allowed,
        "requires_human_approval": res.requires_human_approval,
        "reason": res.reason,
    }


@router.post("/projects/{project_id}/analyze")
def analyze_project(
    project_id: str,
    payload: AnalyzeProjectRequest,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_WRITE)
    ),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Run PIA-coordinated SEI/AEI/SDI/EBG analysis and record KG provenance."""
    principal, ws, _ = ctx
    proj = db.execute(
        select(Project).where(Project.id == project_id, Project.workspace_id == ws.id)
    ).scalar_one_or_none()
    if proj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    res = run_engineering_analysis(
        db, project=proj, actor_user_id=principal.user.id, proposed_change=payload.proposed_change
    )
    db.commit()
    return {
        "project_id": res.project_id,
        "domain": res.domain,
        "sei_architecture_notes": res.sei_architecture_notes,
        "sdi_design_boundaries": res.sdi_design_boundaries,
        "aei_ai_guidance": res.aei_ai_guidance,
        "ebg_build_guidance": res.ebg_build_guidance,
        "change_impact_summary": res.change_impact_summary,
        "recommended_agents": res.recommended_agents,
    }


@router.post("/kg/edges", status_code=status.HTTP_201_CREATED)
def create_kg_edge_endpoint(
    payload: CreateKgEdgeRequest,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_WRITE)
    ),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Add a typed, provenance-tracked Knowledge Graph edge in the workspace."""
    _, ws, _ = ctx
    edge = add_kg_edge(
        db,
        workspace_id=ws.id,
        source_type=payload.source_type,
        source_id=payload.source_id,
        relation_type=payload.relation_type,
        target_type=payload.target_type,
        target_id=payload.target_id,
        provenance=payload.provenance,
    )
    db.commit()
    return {"id": edge.id, "relation_type": edge.relation_type, "provenance": edge.provenance}


@router.get("/kg/edges")
def list_kg_edges_endpoint(
    source_id: str | None = None,
    relation_type: str | None = None,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_READ)
    ),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    """Query tenant-isolated Knowledge Graph edges."""
    _, ws, _ = ctx
    edges = query_kg_edges(db, workspace_id=ws.id, source_id=source_id, relation_type=relation_type)
    return [
        {
            "id": e.id,
            "source_type": e.source_type,
            "source_id": e.source_id,
            "relation_type": e.relation_type,
            "target_type": e.target_type,
            "target_id": e.target_id,
            "provenance": e.provenance,
            "metadata": json.loads(e.metadata_json),
        }
        for e in edges
    ]


@router.post("/projects/{project_id}/memory", status_code=status.HTTP_201_CREATED)
def propose_memory_endpoint(
    project_id: str,
    payload: CreateMemoryRequest,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_WRITE)
    ),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Propose a curated EGM entry (rejects secrets and raw chat dumps)."""
    principal, ws, _ = ctx
    proj = db.execute(
        select(Project).where(Project.id == project_id, Project.workspace_id == ws.id)
    ).scalar_one_or_none()
    if proj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    try:
        entry = create_memory_entry(
            db,
            project=proj,
            actor_user_id=principal.user.id,
            entry_type=payload.entry_type,
            title=payload.title,
            content=payload.content,
            provenance=payload.provenance,
            sensitivity=payload.sensitivity,
            retention_days=payload.retention_days,
        )
    except MemorySecurityError as exc:
        record_audit_event(
            db,
            action="egm.security_rejected",
            target_type="project",
            target_id=project_id,
            outcome="denied",
            actor_user_id=principal.user.id,
            workspace_id=ws.id,
            detail=str(exc),
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    db.commit()
    return {
        "id": entry.id,
        "title": entry.title,
        "approval_status": entry.approval_status,
        "sensitivity": entry.sensitivity,
    }


@router.post("/projects/{project_id}/memory/{entry_id}/approve")
def approve_memory_endpoint(
    project_id: str,
    entry_id: str,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_WRITE)
    ),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Approve a proposed EGM entry."""
    principal, ws, _ = ctx
    entry = db.execute(
        select(MemoryEntry).where(
            MemoryEntry.id == entry_id,
            MemoryEntry.project_id == project_id,
            MemoryEntry.workspace_id == ws.id,
        )
    ).scalar_one_or_none()
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Memory entry not found.")
    approve_memory_entry(db, entry=entry, actor_user_id=principal.user.id)
    db.commit()
    return {"id": entry.id, "approval_status": entry.approval_status}


@router.get("/projects/{project_id}/memory")
def list_memory_endpoint(
    project_id: str,
    limit: int = 20,
    offset: int = 0,
    entry_type: str | None = None,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_READ)
    ),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    """List workspace- and project-scoped EGM entries with pagination and filtering."""
    _, ws, _ = ctx
    stmt = select(MemoryEntry).where(
        MemoryEntry.workspace_id == ws.id, MemoryEntry.project_id == project_id
    )
    if entry_type is not None:
        stmt = stmt.where(MemoryEntry.entry_type == entry_type)
    rows = (
        db.execute(
            stmt.order_by(MemoryEntry.created_at.asc())
            .limit(max(1, min(limit, 100)))
            .offset(max(0, offset))
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": r.id,
            "entry_type": r.entry_type,
            "title": r.title,
            "content": r.content,
            "provenance": r.provenance,
            "sensitivity": r.sensitivity,
            "approval_status": r.approval_status,
        }
        for r in rows
    ]
