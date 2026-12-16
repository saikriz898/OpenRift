"""Workspace-scoped PORI REST API endpoints."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    Incident,
    IncidentDiagnosis,
    Membership,
    MonitorTarget,
    PoriJob,
    RecoveryProposal,
    Workspace,
)
from app.pori.engine import (
    PoriPolicyError,
    PoriStateError,
    build_incident_report,
    create_recovery_proposal,
    diagnose_incident,
    execute_recovery_proposal,
    issue_recovery_approval,
    record_health_check,
    verify_recovery,
)
from app.pori.queue import enqueue_job, replay_dead_letter_job
from app.pori.ssrf import SsrfValidationError, validate_probe_url
from app.security.rbac import Permission, Principal, Role, get_db, require_workspace_permission

router = APIRouter(prefix="/api/v1/workspaces/{workspace_id}/pori", tags=["pori"])


class CreateTargetRequest(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    provider: Literal["render", "vercel", "http"]
    target_url: str = Field(min_length=8, max_length=512)
    service_ref: str = ""
    failure_threshold: int = Field(default=3, ge=1, le=20)
    cooldown_seconds: int = Field(default=300, ge=0, le=86400)


class ProbeRequest(BaseModel):
    healthy: bool
    status_code: int | None = None
    detail: str = ""


class DiagnoseRequest(BaseModel):
    facts: list[str]
    assumptions: list[str] = Field(default_factory=list)
    unknowns: list[str] = Field(default_factory=list)
    root_causes: list[str]
    confidence: Literal["low", "medium", "high"] = "medium"
    verification_criteria: str = "GET /healthz returns 200"


class ProposeRecoveryRequest(BaseModel):
    diagnosis_id: str | None = None
    action_level: Literal["L1", "L2", "L3"]
    provider: Literal["render", "vercel", "http"]
    operation: str = Field(min_length=2, max_length=64)
    params: dict[str, Any] = Field(default_factory=dict)


class ApproveRecoveryRequest(BaseModel):
    proposal_digest: str = Field(min_length=64, max_length=64)


class ExecuteRecoveryRequest(BaseModel):
    approval_token: str = ""
    reconciled: bool = False


class VerifyRecoveryRequest(BaseModel):
    service_healthy: bool
    escalate_on_failure: bool = False


class EnqueueJobRequest(BaseModel):
    job_type: str
    idempotency_key: str
    payload: dict[str, Any] = Field(default_factory=dict)


@router.post("/targets", status_code=status.HTTP_201_CREATED)
def create_monitor_target(
    payload: CreateTargetRequest,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_WRITE)
    ),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    _, ws, _ = ctx
    try:
        safe_url = validate_probe_url(payload.target_url)
    except SsrfValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    target = MonitorTarget(
        workspace_id=ws.id,
        name=payload.name.strip(),
        provider=payload.provider,
        target_url=safe_url,
        service_ref=payload.service_ref,
        failure_threshold=payload.failure_threshold,
        cooldown_seconds=payload.cooldown_seconds,
    )
    db.add(target)
    db.commit()
    return {"id": target.id, "name": target.name, "target_url": target.target_url}


@router.post("/targets/{target_id}/probe")
def probe_target(
    target_id: str,
    payload: ProbeRequest,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_WRITE)
    ),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    _, ws, _ = ctx
    target = db.execute(
        select(MonitorTarget).where(
            MonitorTarget.id == target_id, MonitorTarget.workspace_id == ws.id
        )
    ).scalar_one_or_none()
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target not found.")
    inc = record_health_check(
        db,
        target=target,
        healthy=payload.healthy,
        status_code=payload.status_code,
        detail=payload.detail,
    )
    db.commit()
    return {
        "consecutive_failures": target.consecutive_failures,
        "incident_id": inc.id if inc else None,
        "incident_status": inc.status if inc else None,
    }


@router.post("/incidents/{incident_id}/diagnose")
def diagnose_incident_endpoint(
    incident_id: str,
    payload: DiagnoseRequest,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_WRITE)
    ),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    principal, ws, _ = ctx
    inc = db.execute(
        select(Incident).where(Incident.id == incident_id, Incident.workspace_id == ws.id)
    ).scalar_one_or_none()
    if inc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    try:
        diag = diagnose_incident(
            db,
            incident=inc,
            actor_id=principal.user.id,
            facts=payload.facts,
            assumptions=payload.assumptions,
            unknowns=payload.unknowns,
            root_causes=payload.root_causes,
            confidence=payload.confidence,
            verification_criteria=payload.verification_criteria,
        )
    except PoriStateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    db.commit()
    return {"diagnosis_id": diag.id, "incident_status": inc.status}


@router.post("/incidents/{incident_id}/proposals", status_code=status.HTTP_201_CREATED)
def propose_recovery_endpoint(
    incident_id: str,
    payload: ProposeRecoveryRequest,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_WRITE)
    ),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    principal, ws, _ = ctx
    inc = db.execute(
        select(Incident).where(Incident.id == incident_id, Incident.workspace_id == ws.id)
    ).scalar_one_or_none()
    if inc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    diag = (
        db.execute(
            select(IncidentDiagnosis).where(
                IncidentDiagnosis.id == payload.diagnosis_id,
                IncidentDiagnosis.incident_id == inc.id,
            )
        ).scalar_one_or_none()
        if payload.diagnosis_id
        else None
    )
    try:
        prop = create_recovery_proposal(
            db,
            incident=inc,
            diagnosis=diag,
            actor_id=principal.user.id,
            action_level=payload.action_level,
            provider=payload.provider,
            operation=payload.operation,
            params=payload.params,
        )
    except PoriPolicyError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except PoriStateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    db.commit()
    return {
        "proposal_id": prop.id,
        "proposal_digest": prop.proposal_digest,
        "status": prop.status,
        "incident_status": inc.status,
    }


@router.post("/incidents/{incident_id}/proposals/{proposal_id}/approve")
def approve_recovery_endpoint(
    incident_id: str,
    proposal_id: str,
    payload: ApproveRecoveryRequest,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_WRITE)
    ),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    principal, ws, membership = ctx
    inc = db.execute(
        select(Incident).where(Incident.id == incident_id, Incident.workspace_id == ws.id)
    ).scalar_one_or_none()
    prop = db.execute(
        select(RecoveryProposal).where(
            RecoveryProposal.id == proposal_id, RecoveryProposal.incident_id == incident_id
        )
    ).scalar_one_or_none()
    if inc is None or prop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proposal not found.")
    try:
        tok = issue_recovery_approval(
            db,
            incident=inc,
            proposal=prop,
            approver_user_id=principal.user.id,
            approver_role=Role(membership.role),
            expected_digest=payload.proposal_digest,
        )
    except PoriPolicyError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    db.commit()
    return {"approval_token": tok, "status": prop.status, "incident_status": inc.status}


@router.post("/incidents/{incident_id}/proposals/{proposal_id}/execute")
def execute_recovery_endpoint(
    incident_id: str,
    proposal_id: str,
    payload: ExecuteRecoveryRequest,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_WRITE)
    ),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    principal, ws, membership = ctx
    inc = db.execute(
        select(Incident).where(Incident.id == incident_id, Incident.workspace_id == ws.id)
    ).scalar_one_or_none()
    prop = db.execute(
        select(RecoveryProposal).where(
            RecoveryProposal.id == proposal_id, RecoveryProposal.incident_id == incident_id
        )
    ).scalar_one_or_none()
    if inc is None or prop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proposal not found.")
    try:
        res = execute_recovery_proposal(
            db,
            incident=inc,
            proposal=prop,
            executor_user_id=principal.user.id,
            executor_role=Role(membership.role),
            approval_token=payload.approval_token,
            reconciled=payload.reconciled,
        )
    except PoriPolicyError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except PoriStateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    db.commit()
    return {"execution": res, "incident_status": inc.status}


@router.post("/incidents/{incident_id}/proposals/{proposal_id}/verify")
def verify_recovery_endpoint(
    incident_id: str,
    proposal_id: str,
    payload: VerifyRecoveryRequest,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_WRITE)
    ),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    principal, ws, _ = ctx
    inc = db.execute(
        select(Incident).where(Incident.id == incident_id, Incident.workspace_id == ws.id)
    ).scalar_one_or_none()
    prop = db.execute(
        select(RecoveryProposal).where(
            RecoveryProposal.id == proposal_id, RecoveryProposal.incident_id == incident_id
        )
    ).scalar_one_or_none()
    if inc is None or prop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proposal not found.")
    try:
        final_state = verify_recovery(
            db,
            incident=inc,
            proposal=prop,
            actor_id=principal.user.id,
            service_healthy=payload.service_healthy,
            escalate_on_failure=payload.escalate_on_failure,
        )
    except PoriStateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    db.commit()
    return {"incident_status": final_state, "verification_status": prop.verification_status}


@router.get("/incidents/{incident_id}/report")
def get_incident_report(
    incident_id: str,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_READ)
    ),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _, ws, _ = ctx
    inc = db.execute(
        select(Incident).where(Incident.id == incident_id, Incident.workspace_id == ws.id)
    ).scalar_one_or_none()
    if inc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    return build_incident_report(db, incident=inc)


@router.post("/jobs", status_code=status.HTTP_201_CREATED)
def enqueue_pori_job(
    payload: EnqueueJobRequest,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_WRITE)
    ),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    _, ws, _ = ctx
    job, created = enqueue_job(
        db,
        workspace_id=ws.id,
        job_type=payload.job_type,
        idempotency_key=payload.idempotency_key,
        payload=payload.payload,
    )
    db.commit()
    return {"id": job.id, "status": job.status, "created": created}


@router.post("/jobs/{job_id}/replay")
def replay_pori_job(
    job_id: str,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.PLAN_WRITE)
    ),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    _, ws, _ = ctx
    job = db.execute(
        select(PoriJob).where(PoriJob.id == job_id, PoriJob.workspace_id == ws.id)
    ).scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    try:
        replay_dead_letter_job(db, job)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    db.commit()
    return {"id": job.id, "status": job.status}
