"""Workspace-scoped UPBI API endpoints with RBAC, tenant isolation, and immutable baselines."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    Membership,
    PlanMilestone,
    PlanRequirement,
    PlanRevision,
    PlanRisk,
    PlanTask,
    Project,
    ProjectAssessment,
    Workspace,
)
from app.security.audit import record_audit_event
from app.security.rbac import Permission, Principal, get_db, require_workspace_permission
from app.upbi.engine import (
    approve_plan_revision,
    create_assessment,
    detect_task_cycle,
    generate_plan_revision,
)
from app.upbi.playbooks import ProjectMode, resolve_playbook

router = APIRouter(prefix="/api/v1/workspaces/{workspace_id}/projects", tags=["upbi"])


class CreateProjectRequest(BaseModel):
    slug: str = Field(min_length=2, max_length=80, pattern=r"^[a-z0-9-]+$")
    name: str = Field(min_length=1, max_length=160)
    mode: ProjectMode
    primary_domain: str = Field(min_length=2, max_length=64)
    secondary_domains: list[str] = Field(default_factory=list)
    summary: str = Field(min_length=5, max_length=4000)


class ProjectResponse(BaseModel):
    id: str
    workspace_id: str
    slug: str
    name: str
    mode: str
    primary_domain: str
    playbook_id: str
    status: str
    created_at: datetime


class CreateAssessmentRequest(BaseModel):
    facts: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    unknowns: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)


class AssessmentResponse(BaseModel):
    id: str
    project_id: str
    mode: str
    playbook_id: str
    facts: list[str]
    assumptions: list[str]
    unknowns: list[str]
    constraints: list[str]
    evidence_refs: list[str]


class RequirementInput(BaseModel):
    code: str | None = None
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=2000)
    epistemic_status: Literal["fact", "assumption", "recommendation"] = "fact"
    priority: Literal["P0", "P1", "P2"] = "P1"
    source_ref: str = "user_intake"


class GeneratePlanRequest(BaseModel):
    assessment_id: str | None = None
    requirements: list[RequirementInput] | None = None


class AddTaskRequest(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=2000)
    domain: str = Field(min_length=2, max_length=64)
    epistemic_status: Literal["fact", "assumption", "recommendation"] = "recommendation"
    depends_on: list[str] = Field(default_factory=list)
    verification_method: str = Field(min_length=1, max_length=256)


class ApprovePlanRequest(BaseModel):
    content_digest: str = Field(min_length=64, max_length=64)
    approval_note: str = ""


class PlanDetailResponse(BaseModel):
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
    milestones: list[dict[str, object]]
    tasks: list[dict[str, object]]
    risks: list[dict[str, str]]


def _get_project_or_404(db: Session, workspace_id: str, project_id: str) -> Project:
    proj = db.execute(
        select(Project).where(Project.id == project_id, Project.workspace_id == workspace_id)
    ).scalar_one_or_none()
    if proj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    return proj


def _serialize_plan(db: Session, rev: PlanRevision) -> PlanDetailResponse:
    reqs = (
        db.execute(select(PlanRequirement).where(PlanRequirement.plan_revision_id == rev.id))
        .scalars()
        .all()
    )
    milestones = (
        db.execute(
            select(PlanMilestone)
            .where(PlanMilestone.plan_revision_id == rev.id)
            .order_by(PlanMilestone.sequence_no.asc())
        )
        .scalars()
        .all()
    )
    tasks = db.execute(select(PlanTask).where(PlanTask.plan_revision_id == rev.id)).scalars().all()
    risks = db.execute(select(PlanRisk).where(PlanRisk.plan_revision_id == rev.id)).scalars().all()

    return PlanDetailResponse(
        id=rev.id,
        project_id=rev.project_id,
        version_number=rev.version_number,
        status=rev.status,
        is_immutable=rev.is_immutable,
        content_digest=rev.content_digest,
        architecture_summary=rev.architecture_summary,
        test_strategy=json.loads(rev.test_strategy_json),
        uncertainty_notes=json.loads(rev.uncertainty_notes_json),
        requirements=[
            {
                "code": r.code,
                "title": r.title,
                "description": r.description,
                "epistemic_status": r.epistemic_status,
                "priority": r.priority,
                "source_ref": r.source_ref,
            }
            for r in reqs
        ],
        milestones=[
            {
                "id": m.id,
                "sequence_no": m.sequence_no,
                "title": m.title,
                "description": m.description,
                "exit_criteria": m.exit_criteria,
            }
            for m in milestones
        ],
        tasks=[
            {
                "code": t.code,
                "title": t.title,
                "domain": t.domain,
                "epistemic_status": t.epistemic_status,
                "depends_on": json.loads(t.depends_on_codes_json),
                "verification_method": t.verification_method,
            }
            for t in tasks
        ],
        risks=[
            {
                "code": rk.code,
                "title": rk.title,
                "severity": rk.severity,
                "likelihood": rk.likelihood,
                "mitigation": rk.mitigation,
                "epistemic_status": rk.epistemic_status,
                "owner_role": rk.owner_role,
            }
            for rk in risks
        ],
    )


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: CreateProjectRequest,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_WRITE)
    ),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    """Create a project intake record and resolve its adaptive domain playbook."""
    principal, ws, _ = ctx
    existing = db.execute(
        select(Project).where(Project.workspace_id == ws.id, Project.slug == payload.slug)
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Project slug already exists in workspace."
        )

    pb = resolve_playbook(payload.primary_domain, payload.summary)
    proj = Project(
        workspace_id=ws.id,
        slug=payload.slug,
        name=payload.name.strip(),
        mode=payload.mode.value,
        primary_domain=pb.domain,
        secondary_domains_json=json.dumps(payload.secondary_domains),
        summary=payload.summary.strip(),
        status="intake",
        created_by=principal.user.id,
    )
    db.add(proj)
    db.flush()
    record_audit_event(
        db,
        action="upbi.project_created",
        target_type="project",
        target_id=proj.id,
        outcome="success",
        actor_user_id=principal.user.id,
        workspace_id=ws.id,
        detail=f"Intake mode={proj.mode} domain={proj.primary_domain} playbook={pb.playbook_id}.",
    )
    db.commit()
    return ProjectResponse(
        id=proj.id,
        workspace_id=proj.workspace_id,
        slug=proj.slug,
        name=proj.name,
        mode=proj.mode,
        primary_domain=proj.primary_domain,
        playbook_id=pb.playbook_id,
        status=proj.status,
        created_at=proj.created_at,
    )


@router.get("", response_model=list[ProjectResponse])
def list_projects(
    limit: int = 20,
    offset: int = 0,
    mode: str | None = None,
    primary_domain: str | None = None,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_READ)
    ),
    db: Session = Depends(get_db),
) -> list[ProjectResponse]:
    """List projects inside the authorized workspace with pagination and filtering."""
    _, ws, _ = ctx
    stmt = select(Project).where(Project.workspace_id == ws.id)
    if mode is not None:
        stmt = stmt.where(Project.mode == mode)
    if primary_domain is not None:
        stmt = stmt.where(Project.primary_domain == primary_domain)
    rows = (
        db.execute(
            stmt.order_by(Project.created_at.asc())
            .limit(max(1, min(limit, 100)))
            .offset(max(0, offset))
        )
        .scalars()
        .all()
    )
    return [
        ProjectResponse(
            id=p.id,
            workspace_id=p.workspace_id,
            slug=p.slug,
            name=p.name,
            mode=p.mode,
            primary_domain=p.primary_domain,
            playbook_id=resolve_playbook(p.primary_domain, p.summary).playbook_id,
            status=p.status,
            created_at=p.created_at,
        )
        for p in rows
    ]


@router.post(
    "/{project_id}/assessments",
    response_model=AssessmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def assess_project(
    project_id: str,
    payload: CreateAssessmentRequest,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_WRITE)
    ),
    db: Session = Depends(get_db),
) -> AssessmentResponse:
    """Record a domain-aware assessment separating facts, assumptions, unknowns, and constraints."""
    principal, ws, _ = ctx
    proj = _get_project_or_404(db, ws.id, project_id)
    assessment = create_assessment(
        db,
        project=proj,
        actor_user_id=principal.user.id,
        facts=payload.facts,
        assumptions=payload.assumptions,
        unknowns=payload.unknowns,
        constraints=payload.constraints,
        evidence_refs=payload.evidence_refs,
    )
    db.commit()
    return AssessmentResponse(
        id=assessment.id,
        project_id=assessment.project_id,
        mode=assessment.mode,
        playbook_id=assessment.playbook_id,
        facts=json.loads(assessment.facts_json),
        assumptions=json.loads(assessment.assumptions_json),
        unknowns=json.loads(assessment.unknowns_json),
        constraints=json.loads(assessment.constraints_json),
        evidence_refs=json.loads(assessment.evidence_refs_json),
    )


@router.post(
    "/{project_id}/plans",
    response_model=PlanDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_plan_revision(
    project_id: str,
    payload: GeneratePlanRequest,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_WRITE)
    ),
    db: Session = Depends(get_db),
) -> PlanDetailResponse:
    """Generate a new versioned PlanRevision for the project."""
    principal, ws, _ = ctx
    proj = _get_project_or_404(db, ws.id, project_id)

    assessment: ProjectAssessment | None = None
    if payload.assessment_id is not None:
        assessment = db.execute(
            select(ProjectAssessment).where(
                ProjectAssessment.id == payload.assessment_id,
                ProjectAssessment.project_id == proj.id,
            )
        ).scalar_one_or_none()
        if assessment is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found for project."
            )

    req_dicts = [r.model_dump() for r in payload.requirements] if payload.requirements else None
    rev = generate_plan_revision(
        db,
        project=proj,
        actor_user_id=principal.user.id,
        assessment=assessment,
        explicit_requirements=req_dicts,  # type: ignore[arg-type]
    )
    db.commit()
    return _serialize_plan(db, rev)


@router.get("/{project_id}/plans/{revision_id}", response_model=PlanDetailResponse)
def get_plan_revision(
    project_id: str,
    revision_id: str,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_READ)
    ),
    db: Session = Depends(get_db),
) -> PlanDetailResponse:
    """Retrieve a specific PlanRevision with requirements, milestones, tasks, and risks."""
    _, ws, _ = ctx
    proj = _get_project_or_404(db, ws.id, project_id)
    rev = db.execute(
        select(PlanRevision).where(
            PlanRevision.id == revision_id, PlanRevision.project_id == proj.id
        )
    ).scalar_one_or_none()
    if rev is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Plan revision not found."
        )
    return _serialize_plan(db, rev)


@router.post("/{project_id}/plans/{revision_id}/tasks", response_model=PlanDetailResponse)
def add_task_to_plan(
    project_id: str,
    revision_id: str,
    payload: AddTaskRequest,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_WRITE)
    ),
    db: Session = Depends(get_db),
) -> PlanDetailResponse:
    """Add a task to a draft plan; rejected with 409 if the baseline is approved/immutable."""
    principal, ws, _ = ctx
    proj = _get_project_or_404(db, ws.id, project_id)
    rev = db.execute(
        select(PlanRevision).where(
            PlanRevision.id == revision_id, PlanRevision.project_id == proj.id
        )
    ).scalar_one_or_none()
    if rev is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Plan revision not found."
        )

    if rev.is_immutable:
        record_audit_event(
            db,
            action="upbi.immutable_baseline_edit_denied",
            target_type="plan_revision",
            target_id=rev.id,
            outcome="denied",
            actor_user_id=principal.user.id,
            workspace_id=ws.id,
            detail=f"Blocked mutation on immutable plan v{rev.version_number}.",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Approved baseline is immutable; create a new plan revision instead.",
        )

    existing_tasks = (
        db.execute(select(PlanTask).where(PlanTask.plan_revision_id == rev.id)).scalars().all()
    )
    graph = [(t.code, json.loads(t.depends_on_codes_json)) for t in existing_tasks]
    graph.append((payload.code, payload.depends_on))
    if detect_task_cycle(graph):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Task dependency introduces a cycle.",
        )

    db.add(
        PlanTask(
            plan_revision_id=rev.id,
            code=payload.code,
            title=payload.title,
            description=payload.description,
            domain=payload.domain,
            epistemic_status=payload.epistemic_status,
            depends_on_codes_json=json.dumps(payload.depends_on),
            verification_method=payload.verification_method,
        )
    )
    record_audit_event(
        db,
        action="upbi.task_added",
        target_type="plan_revision",
        target_id=rev.id,
        outcome="success",
        actor_user_id=principal.user.id,
        workspace_id=ws.id,
        detail=f"Added task {payload.code} to draft v{rev.version_number}.",
    )
    db.commit()
    return _serialize_plan(db, rev)


@router.post("/{project_id}/plans/{revision_id}/approve", response_model=PlanDetailResponse)
def approve_plan(
    project_id: str,
    revision_id: str,
    payload: ApprovePlanRequest,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_WRITE)
    ),
    db: Session = Depends(get_db),
) -> PlanDetailResponse:
    """Bind human approval to content_digest and freeze the PlanRevision as immutable."""
    principal, ws, _ = ctx
    proj = _get_project_or_404(db, ws.id, project_id)
    rev = db.execute(
        select(PlanRevision).where(
            PlanRevision.id == revision_id, PlanRevision.project_id == proj.id
        )
    ).scalar_one_or_none()
    if rev is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Plan revision not found."
        )

    try:
        approve_plan_revision(
            db,
            project=proj,
            revision=rev,
            actor_user_id=principal.user.id,
            expected_digest=payload.content_digest,
            approval_note=payload.approval_note,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    db.commit()
    return _serialize_plan(db, rev)
