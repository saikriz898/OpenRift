"""PORI core engine: monitoring, incident lifecycle, diagnosis, L1/L2/L3, and verification."""

from __future__ import annotations

import hashlib
import json
import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_token
from app.db.models import (
    Incident,
    IncidentDiagnosis,
    IncidentEvent,
    IncidentEvidence,
    MonitorTarget,
    RecoveryProposal,
)
from app.security.audit import record_audit_event
from app.security.rbac import ROLE_PERMISSIONS, Permission, Role

ALLOWED_INCIDENT_TRANSITIONS: dict[str, frozenset[str]] = {
    "DETECTED": frozenset({"TRIAGING", "ESCALATED"}),
    "TRIAGING": frozenset({"INVESTIGATING", "ESCALATED"}),
    "INVESTIGATING": frozenset({"DIAGNOSED", "ESCALATED"}),
    "DIAGNOSED": frozenset({"RECOVERY_PROPOSED", "ESCALATED"}),
    "RECOVERY_PROPOSED": frozenset({"AWAITING_APPROVAL", "APPROVED", "ESCALATED"}),
    "AWAITING_APPROVAL": frozenset({"APPROVED", "ESCALATED"}),
    "APPROVED": frozenset({"EXECUTING", "ESCALATED"}),
    "EXECUTING": frozenset({"VERIFYING", "FAILED", "ESCALATED"}),
    "VERIFYING": frozenset({"RESOLVED", "FAILED", "ESCALATED"}),
    "FAILED": frozenset({"RECOVERY_PROPOSED", "ESCALATED"}),
    "RESOLVED": frozenset(),
    "ESCALATED": frozenset(),
}

L1_SAFE_OPERATIONS = frozenset({"diagnostics.snapshot", "cache.refresh"})
NON_IDEMPOTENT_KEYWORDS = ("payment", "booking", "purchase", "charge", "refund")


class PoriPolicyError(PermissionError):
    """Raised when L1/L2/L3 policy, approval binding, or permission revalidation fails."""


class PoriStateError(ValueError):
    """Raised on invalid incident state transition or missing prerequisites."""


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt


def compute_proposal_digest(
    *,
    incident_id: str,
    action_level: str,
    provider: str,
    operation: str,
    params: dict[str, Any],
) -> str:
    canonical = json.dumps(
        {
            "incident_id": incident_id,
            "action_level": action_level,
            "provider": provider,
            "operation": operation,
            "params": params,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def transition_incident(
    db: Session,
    *,
    incident: Incident,
    to_status: str,
    actor_id: str,
    note: str = "",
) -> IncidentEvent:
    """Enforce explicit incident state-machine transitions with immutable history."""
    allowed = ALLOWED_INCIDENT_TRANSITIONS.get(incident.status, frozenset())
    if to_status not in allowed:
        raise PoriStateError(f"Illegal incident transition: {incident.status} -> {to_status}.")
    prev = incident.status
    incident.status = to_status
    if to_status == "RESOLVED":
        incident.resolved_at = datetime.now(UTC)

    ev = IncidentEvent(
        incident_id=incident.id,
        from_status=prev,
        to_status=to_status,
        actor_id=actor_id,
        note=note,
    )
    db.add(ev)
    record_audit_event(
        db,
        action="pori.incident_transition",
        target_type="incident",
        target_id=incident.id,
        outcome="success",
        actor_user_id=actor_id if actor_id != "pori-worker" else None,
        workspace_id=incident.workspace_id,
        detail=f"{prev} -> {to_status}: {note}",
    )
    db.flush()
    return ev


def record_health_check(
    db: Session,
    *,
    target: MonitorTarget,
    healthy: bool,
    status_code: int | None = None,
    detail: str = "",
) -> Incident | None:
    """Threshold-based detection with transient suppression, dedup, and cooldown."""
    now = datetime.now(UTC)
    if healthy:
        target.consecutive_failures = 0
        db.flush()
        return None

    target.consecutive_failures += 1
    if target.consecutive_failures < target.failure_threshold:
        db.flush()
        return None  # suppress transient single failures

    dedup_key = f"target:{target.id}:unhealthy"
    open_inc = db.execute(
        select(Incident).where(
            Incident.workspace_id == target.workspace_id,
            Incident.dedup_key == dedup_key,
            Incident.status.notin_(["RESOLVED", "ESCALATED"]),
        )
    ).scalar_one_or_none()

    if open_inc is not None:
        db.add(
            IncidentEvidence(
                incident_id=open_inc.id,
                source="health_probe",
                summary=f"Repeated failure (status={status_code}): {detail}",
                payload_json=json.dumps({"status_code": status_code, "detail": detail}),
            )
        )
        db.flush()
        return open_inc

    if target.last_incident_at is not None:
        elapsed = (now - _ensure_utc(target.last_incident_at)).total_seconds()
        if elapsed < target.cooldown_seconds:
            db.flush()
            return None

    inc = Incident(
        workspace_id=target.workspace_id,
        target_id=target.id,
        dedup_key=dedup_key,
        title=f"Service unhealthy: {target.name}",
        severity="high",
        status="DETECTED",
    )
    db.add(inc)
    db.flush()
    target.last_incident_at = now
    db.add(
        IncidentEvent(
            incident_id=inc.id,
            from_status="NONE",
            to_status="DETECTED",
            actor_id="pori-monitor",
            note=f"Reached failure_threshold={target.failure_threshold}.",
        )
    )
    db.add(
        IncidentEvidence(
            incident_id=inc.id,
            source="health_probe",
            summary=f"Health probe failed (status={status_code}): {detail}",
            payload_json=json.dumps({"status_code": status_code, "detail": detail}),
        )
    )
    record_audit_event(
        db,
        action="pori.incident_detected",
        target_type="incident",
        target_id=inc.id,
        outcome="success",
        workspace_id=target.workspace_id,
        detail=f"Detected incident on target {target.name}.",
    )
    db.flush()
    return inc


def diagnose_incident(
    db: Session,
    *,
    incident: Incident,
    actor_id: str,
    facts: list[str],
    assumptions: list[str],
    unknowns: list[str],
    root_causes: list[str],
    confidence: str,
    verification_criteria: str,
) -> IncidentDiagnosis:
    """Create an evidence-backed diagnosis separating facts from assumptions."""
    if incident.status == "DETECTED":
        transition_incident(db, incident=incident, to_status="TRIAGING", actor_id=actor_id)
    if incident.status == "TRIAGING":
        transition_incident(db, incident=incident, to_status="INVESTIGATING", actor_id=actor_id)
    if incident.status == "INVESTIGATING":
        transition_incident(db, incident=incident, to_status="DIAGNOSED", actor_id=actor_id)

    diag = IncidentDiagnosis(
        incident_id=incident.id,
        facts_json=json.dumps(facts),
        assumptions_json=json.dumps(assumptions),
        unknowns_json=json.dumps(unknowns),
        root_causes_json=json.dumps(root_causes),
        confidence=confidence,
        verification_criteria=verification_criteria,
    )
    db.add(diag)
    db.flush()
    return diag


def create_recovery_proposal(
    db: Session,
    *,
    incident: Incident,
    diagnosis: IncidentDiagnosis | None,
    actor_id: str,
    action_level: str,
    provider: str,
    operation: str,
    params: dict[str, Any],
) -> RecoveryProposal:
    """Create an L1/L2/L3 recovery proposal bound to a deterministic proposal_digest."""
    if action_level not in ("L1", "L2", "L3"):
        raise PoriPolicyError("action_level must be L1, L2, or L3.")
    if action_level == "L1" and operation not in L1_SAFE_OPERATIONS:
        raise PoriPolicyError(
            f"Operation '{operation}' is not allow-listed for L1 automatic execution."
        )

    if incident.status == "DIAGNOSED":
        transition_incident(db, incident=incident, to_status="RECOVERY_PROPOSED", actor_id=actor_id)

    digest = compute_proposal_digest(
        incident_id=incident.id,
        action_level=action_level,
        provider=provider,
        operation=operation,
        params=params,
    )
    proposal = RecoveryProposal(
        incident_id=incident.id,
        diagnosis_id=diagnosis.id if diagnosis else None,
        action_level=action_level,
        provider=provider,
        operation=operation,
        params_json=json.dumps(params),
        proposal_digest=digest,
        status="APPROVED" if action_level == "L1" else "AWAITING_APPROVAL",
    )
    db.add(proposal)
    db.flush()

    target_status = "APPROVED" if action_level == "L1" else "AWAITING_APPROVAL"
    if incident.status in ("RECOVERY_PROPOSED", "FAILED"):
        if incident.status == "FAILED":
            transition_incident(
                db, incident=incident, to_status="RECOVERY_PROPOSED", actor_id=actor_id
            )
        transition_incident(db, incident=incident, to_status=target_status, actor_id=actor_id)

    return proposal


def issue_recovery_approval(
    db: Session,
    *,
    incident: Incident,
    proposal: RecoveryProposal,
    approver_user_id: str,
    approver_role: Role,
    expected_digest: str,
    ttl_seconds: int = 300,
) -> str:
    """Issue a single-use, digest-bound approval token enforcing L2/L3 RBAC."""
    if proposal.action_level == "L3" and approver_role != Role.OWNER:
        raise PoriPolicyError("L3 critical recovery requires explicit OWNER authorization.")
    if (
        proposal.action_level == "L2"
        and Permission.PLAN_WRITE not in ROLE_PERMISSIONS[approver_role]
    ):
        raise PoriPolicyError("L2 recovery requires write-capable workspace authorization.")
    if proposal.proposal_digest != expected_digest:
        raise PoriPolicyError("Proposal digest mismatch; stale approval rejected.")

    raw_token = f"or_rec_{secrets.token_urlsafe(24)}"
    now = datetime.now(UTC)
    proposal.approval_token_hash = hash_token(raw_token)
    proposal.approved_by = approver_user_id
    proposal.approved_at = now
    proposal.approval_expires_at = now + timedelta(seconds=ttl_seconds)
    proposal.status = "APPROVED"
    if incident.status == "AWAITING_APPROVAL":
        transition_incident(db, incident=incident, to_status="APPROVED", actor_id=approver_user_id)

    record_audit_event(
        db,
        action="pori.recovery_approved",
        target_type="recovery_proposal",
        target_id=proposal.id,
        outcome="success",
        actor_user_id=approver_user_id,
        workspace_id=incident.workspace_id,
        detail=(
            f"Approved {proposal.action_level} {proposal.operation} "
            f"digest={expected_digest[:12]}."
        ),
    )
    db.flush()
    return raw_token


def execute_recovery_proposal(
    db: Session,
    *,
    incident: Incident,
    proposal: RecoveryProposal,
    executor_user_id: str,
    executor_role: Role,
    approval_token: str = "",
    reconciled: bool = False,
    adapter_fn: Callable[[str, dict[str, Any]], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Execute an L1/L2/L3 recovery proposal after revalidating permissions and single-use token."""
    op_lower = proposal.operation.lower()
    if any(kw in op_lower for kw in NON_IDEMPOTENT_KEYWORDS) and not reconciled:
        raise PoriPolicyError(
            "Non-idempotent business operation requires provider reconciliation before execution."
        )

    if proposal.action_level == "L1":
        if proposal.operation not in L1_SAFE_OPERATIONS:
            raise PoriPolicyError("Operation not allowed under L1 policy.")
    else:
        if proposal.action_level == "L3" and executor_role != Role.OWNER:
            raise PoriPolicyError("L3 execution requires OWNER authorization.")
        if (
            proposal.action_level == "L2"
            and Permission.PLAN_WRITE not in ROLE_PERMISSIONS[executor_role]
        ):
            raise PoriPolicyError("L2 execution requires write-capable role.")
        if not approval_token or proposal.approval_token_hash != hash_token(approval_token):
            raise PoriPolicyError("Invalid or already-consumed recovery approval token.")
        if proposal.approval_expires_at is None or _ensure_utc(
            proposal.approval_expires_at
        ) < datetime.now(UTC):
            raise PoriPolicyError("Recovery approval token has expired.")
        if proposal.approved_by != executor_user_id and executor_role != Role.OWNER:
            raise PoriPolicyError("Approval token is bound to a different principal.")
        # Consume single-use token immediately before execution
        proposal.approval_token_hash = None

    params = json.loads(proposal.params_json)
    expected_digest = compute_proposal_digest(
        incident_id=incident.id,
        action_level=proposal.action_level,
        provider=proposal.provider,
        operation=proposal.operation,
        params=params,
    )
    if expected_digest != proposal.proposal_digest:
        raise PoriPolicyError("Proposal parameters mutated after approval; execution aborted.")

    transition_incident(db, incident=incident, to_status="EXECUTING", actor_id=executor_user_id)

    try:
        provider_resp = (
            adapter_fn(proposal.operation, params)
            if adapter_fn is not None
            else {"accepted": True, "operation": proposal.operation, "mode": "simulated"}
        )
        result = {
            "action_accepted": True,
            "action_completed": True,
            "provider_response": provider_resp,
        }
        proposal.execution_result_json = json.dumps(result)
        proposal.status = "EXECUTED"
        transition_incident(db, incident=incident, to_status="VERIFYING", actor_id=executor_user_id)
        record_audit_event(
            db,
            action="pori.recovery_executed",
            target_type="recovery_proposal",
            target_id=proposal.id,
            outcome="success",
            actor_user_id=executor_user_id,
            workspace_id=incident.workspace_id,
            detail=f"Executed {proposal.action_level} {proposal.operation}.",
        )
        db.flush()
        return result
    except Exception as exc:
        proposal.status = "FAILED"
        transition_incident(
            db,
            incident=incident,
            to_status="FAILED",
            actor_id=executor_user_id,
            note=type(exc).__name__,
        )
        db.flush()
        raise


def verify_recovery(
    db: Session,
    *,
    incident: Incident,
    proposal: RecoveryProposal,
    actor_id: str,
    service_healthy: bool,
    escalate_on_failure: bool = False,
) -> str:
    """Verify service health separately from action acceptance and resolve/fail/escalate."""
    if incident.status != "VERIFYING":
        raise PoriStateError("Incident must be in VERIFYING state before verification.")

    if service_healthy:
        proposal.verification_status = "RECOVERY_VERIFIED"
        transition_incident(
            db,
            incident=incident,
            to_status="RESOLVED",
            actor_id=actor_id,
            note="Post-recovery health verified.",
        )
        db.flush()
        return "RESOLVED"

    proposal.verification_status = "SERVICE_UNHEALTHY"
    target_state = "ESCALATED" if escalate_on_failure else "FAILED"
    transition_incident(
        db,
        incident=incident,
        to_status=target_state,
        actor_id=actor_id,
        note="Action accepted by provider, but service remains unhealthy.",
    )
    db.flush()
    return target_state


def build_incident_report(db: Session, *, incident: Incident) -> dict[str, Any]:
    """Assemble full operational incident & recovery report."""
    events = (
        db.execute(
            select(IncidentEvent)
            .where(IncidentEvent.incident_id == incident.id)
            .order_by(IncidentEvent.created_at.asc())
        )
        .scalars()
        .all()
    )
    evidence = (
        db.execute(select(IncidentEvidence).where(IncidentEvidence.incident_id == incident.id))
        .scalars()
        .all()
    )
    diagnoses = (
        db.execute(select(IncidentDiagnosis).where(IncidentDiagnosis.incident_id == incident.id))
        .scalars()
        .all()
    )
    proposals = (
        db.execute(select(RecoveryProposal).where(RecoveryProposal.incident_id == incident.id))
        .scalars()
        .all()
    )
    return {
        "incident": {
            "id": incident.id,
            "title": incident.title,
            "severity": incident.severity,
            "status": incident.status,
            "correlation_id": incident.correlation_id,
        },
        "timeline": [
            {"from": e.from_status, "to": e.to_status, "actor": e.actor_id, "note": e.note}
            for e in events
        ],
        "evidence": [{"source": ev.source, "summary": ev.summary} for ev in evidence],
        "diagnoses": [
            {
                "facts": json.loads(d.facts_json),
                "assumptions": json.loads(d.assumptions_json),
                "unknowns": json.loads(d.unknowns_json),
                "root_causes": json.loads(d.root_causes_json),
                "confidence": d.confidence,
            }
            for d in diagnoses
        ],
        "proposals": [
            {
                "id": p.id,
                "action_level": p.action_level,
                "operation": p.operation,
                "status": p.status,
                "verification_status": p.verification_status,
            }
            for p in proposals
        ],
    }
