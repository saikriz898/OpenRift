"""UPBI engine: epistemic assessment, plan generation, cycle check, and immutable baselines."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    PlanMilestone,
    PlanRequirement,
    PlanRevision,
    PlanRisk,
    PlanTask,
    Project,
    ProjectAssessment,
)
from app.security.audit import record_audit_event
from app.upbi.playbooks import ProjectMode, resolve_playbook


def detect_task_cycle(tasks: list[tuple[str, list[str]]]) -> bool:
    """Return True if task dependency graph contains a cycle."""
    graph = {code: list(deps) for code, deps in tasks}
    visiting: set[str] = set()
    visited: set[str] = set()

    def _dfs(node: str) -> bool:
        if node in visiting:
            return True
        if node in visited:
            return False
        visiting.add(node)
        for dep in graph.get(node, []):
            if dep in graph and _dfs(dep):
                return True
        visiting.remove(node)
        visited.add(node)
        return False

    return any(_dfs(code) for code in graph)


def compute_plan_digest(
    *,
    project_id: str,
    version_number: int,
    architecture_summary: str,
    requirements: list[dict[str, str]],
    milestones: list[dict[str, object]],
    tasks: list[dict[str, object]],
    risks: list[dict[str, str]],
) -> str:
    """Compute deterministic SHA-256 digest for approval binding."""
    canonical = json.dumps(
        {
            "project_id": project_id,
            "version_number": version_number,
            "architecture_summary": architecture_summary,
            "requirements": requirements,
            "milestones": milestones,
            "tasks": tasks,
            "risks": risks,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def create_assessment(
    db: Session,
    *,
    project: Project,
    actor_user_id: str,
    facts: list[str],
    assumptions: list[str],
    unknowns: list[str],
    constraints: list[str],
    evidence_refs: list[str],
) -> ProjectAssessment:
    """Create a domain-aware assessment preserving epistemic separation."""
    pb = resolve_playbook(project.primary_domain, project.summary)
    mode_unknowns = list(unknowns)
    if project.mode == ProjectMode.RECOVERY.value and not facts:
        mode_unknowns.append("Root cause evidence for failed project has not yet been supplied.")
    if (
        project.mode in (ProjectMode.EXISTING.value, ProjectMode.UPGRADE.value)
        and not evidence_refs
    ):
        mode_unknowns.append("Existing system inventory or baseline artifacts not yet attached.")

    assessment = ProjectAssessment(
        project_id=project.id,
        mode=project.mode,
        playbook_id=pb.playbook_id,
        facts_json=json.dumps(facts),
        assumptions_json=json.dumps(assumptions),
        unknowns_json=json.dumps(mode_unknowns),
        constraints_json=json.dumps(constraints),
        evidence_refs_json=json.dumps(evidence_refs),
        created_by=actor_user_id,
    )
    db.add(assessment)
    db.flush()
    record_audit_event(
        db,
        action="upbi.assessment_created",
        target_type="project_assessment",
        target_id=assessment.id,
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=project.workspace_id,
        detail=f"Created {project.mode} assessment using {pb.playbook_id}.",
    )
    return assessment


def generate_plan_revision(
    db: Session,
    *,
    project: Project,
    actor_user_id: str,
    assessment: ProjectAssessment | None = None,
    explicit_requirements: list[dict[str, str]] | None = None,
) -> PlanRevision:
    """Generate a traceable, domain-adaptive PlanRevision without silently inventing facts."""
    pb = resolve_playbook(project.primary_domain, project.summary)
    latest = db.execute(
        select(PlanRevision)
        .where(PlanRevision.project_id == project.id)
        .order_by(PlanRevision.version_number.desc())
        .limit(1)
    ).scalar_one_or_none()
    next_version = (latest.version_number + 1) if latest else 1

    # Mode-specific initial step
    mode_prefix = {
        ProjectMode.NEW.value: ("T-000", "Initial Concept & Constraint Baseline"),
        ProjectMode.EXISTING.value: ("T-000", "Baseline Audit & Current-State Mapping"),
        ProjectMode.UPGRADE.value: ("T-000", "Compatibility & Migration Impact Analysis"),
        ProjectMode.RECOVERY.value: (
            "T-000",
            "Failure Triage, Stabilization & Root-Cause Evidence",
        ),
    }[project.mode]

    reqs_data: list[dict[str, str]] = []
    if explicit_requirements:
        for idx, r in enumerate(explicit_requirements, start=1):
            reqs_data.append(
                {
                    "code": r.get("code") or f"REQ-{idx:03d}",
                    "title": r["title"],
                    "description": r["description"],
                    "epistemic_status": r.get("epistemic_status", "fact"),
                    "priority": r.get("priority", "P1"),
                    "source_ref": r.get("source_ref", "user_intake"),
                }
            )
    else:
        reqs_data.append(
            {
                "code": "REQ-001",
                "title": f"{project.name} — Core Scope Baseline",
                "description": project.summary,
                "epistemic_status": "fact",
                "priority": "P0",
                "source_ref": "project_intake",
            }
        )

    milestones_data: list[dict[str, Any]] = []
    tasks_data: list[dict[str, Any]] = []

    for seq, (m_title, m_desc, m_exit) in enumerate(pb.milestone_templates, start=1):
        milestones_data.append(
            {
                "sequence_no": seq,
                "title": m_title,
                "description": m_desc,
                "exit_criteria": m_exit,
            }
        )
        if seq == 1:
            tasks_data.append(
                {
                    "code": mode_prefix[0],
                    "milestone_seq": seq,
                    "title": mode_prefix[1],
                    "description": f"Execute {project.mode} intake verification for {pb.domain}.",
                    "domain": pb.domain,
                    "epistemic_status": "recommendation",
                    "depends_on": [],
                    "verification_method": m_exit,
                }
            )
        t_code = f"T-{seq:03d}"
        prev_code = mode_prefix[0] if seq == 1 else f"T-{seq - 1:03d}"
        tasks_data.append(
            {
                "code": t_code,
                "milestone_seq": seq,
                "title": m_title,
                "description": m_desc,
                "domain": pb.domain,
                "epistemic_status": "recommendation",
                "depends_on": [prev_code],
                "verification_method": m_exit,
            }
        )

    if detect_task_cycle([(str(t["code"]), list(t["depends_on"])) for t in tasks_data]):
        raise ValueError("Generated task graph contains a dependency cycle.")

    risks_data: list[dict[str, str]] = []
    for idx, (r_title, sev, lik, mit) in enumerate(pb.default_risks, start=1):
        risks_data.append(
            {
                "code": f"RISK-{idx:03d}",
                "title": r_title,
                "severity": sev,
                "likelihood": lik,
                "mitigation": mit,
                "epistemic_status": "recommendation",
                "owner_role": "domain_expert" if pb.requires_human_expert_gate else "project_owner",
            }
        )

    uncertainty_notes: list[str] = []
    if pb.requires_human_expert_gate:
        uncertainty_notes.append(
            f"Domain '{pb.domain}' requires qualified human expert review before execution."
        )
    if assessment is None:
        uncertainty_notes.append(
            "Plan generated without a prior ProjectAssessment; "
            "facts/unknowns not yet formally captured."
        )

    arch_summary = f"[{pb.domain} / {project.mode}] {pb.architecture_guidance}"
    digest = compute_plan_digest(
        project_id=project.id,
        version_number=next_version,
        architecture_summary=arch_summary,
        requirements=reqs_data,
        milestones=milestones_data,
        tasks=tasks_data,
        risks=risks_data,
    )

    rev = PlanRevision(
        project_id=project.id,
        assessment_id=assessment.id if assessment else None,
        version_number=next_version,
        status="draft",
        is_immutable=False,
        content_digest=digest,
        architecture_summary=arch_summary,
        test_strategy_json=json.dumps(list(pb.default_test_strategy)),
        uncertainty_notes_json=json.dumps(uncertainty_notes),
        created_by=actor_user_id,
    )
    db.add(rev)
    db.flush()

    for r in reqs_data:
        db.add(
            PlanRequirement(
                plan_revision_id=rev.id,
                code=r["code"],
                title=r["title"],
                description=r["description"],
                epistemic_status=r["epistemic_status"],
                priority=r["priority"],
                source_ref=r["source_ref"],
            )
        )

    milestone_by_seq: dict[int, PlanMilestone] = {}
    for m in milestones_data:
        ms = PlanMilestone(
            plan_revision_id=rev.id,
            sequence_no=int(m["sequence_no"]),
            title=str(m["title"]),
            description=str(m["description"]),
            exit_criteria=str(m["exit_criteria"]),
        )
        db.add(ms)
        db.flush()
        milestone_by_seq[ms.sequence_no] = ms

    for t in tasks_data:
        ms_id = milestone_by_seq[int(t["milestone_seq"])].id
        db.add(
            PlanTask(
                plan_revision_id=rev.id,
                milestone_id=ms_id,
                code=str(t["code"]),
                title=str(t["title"]),
                description=str(t["description"]),
                domain=str(t["domain"]),
                epistemic_status=str(t["epistemic_status"]),
                depends_on_codes_json=json.dumps(t["depends_on"]),
                verification_method=str(t["verification_method"]),
            )
        )

    for rk in risks_data:
        db.add(
            PlanRisk(
                plan_revision_id=rev.id,
                code=rk["code"],
                title=rk["title"],
                severity=rk["severity"],
                likelihood=rk["likelihood"],
                mitigation=rk["mitigation"],
                epistemic_status=rk["epistemic_status"],
                owner_role=rk["owner_role"],
            )
        )

    record_audit_event(
        db,
        action="upbi.plan_generated",
        target_type="plan_revision",
        target_id=rev.id,
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=project.workspace_id,
        detail=f"Generated plan v{next_version} ({pb.playbook_id}) digest={digest[:12]}.",
    )
    return rev


def approve_plan_revision(
    db: Session,
    *,
    project: Project,
    revision: PlanRevision,
    actor_user_id: str,
    expected_digest: str,
    approval_note: str = "",
) -> PlanRevision:
    """Bind human approval to exact content_digest and freeze revision as immutable baseline."""
    if revision.is_immutable:
        raise ValueError("Plan revision is already an immutable approved baseline.")
    if revision.content_digest != expected_digest:
        raise ValueError("Approval digest mismatch; review the current plan revision.")

    prior_approved = (
        db.execute(
            select(PlanRevision).where(
                PlanRevision.project_id == project.id,
                PlanRevision.status == "approved",
            )
        )
        .scalars()
        .all()
    )
    for prior in prior_approved:
        prior.status = "superseded"

    revision.status = "approved"
    revision.is_immutable = True
    revision.approved_by = actor_user_id
    revision.approved_at = datetime.now(UTC)
    revision.approval_note = approval_note.strip()
    project.status = "planned"

    record_audit_event(
        db,
        action="upbi.plan_approved",
        target_type="plan_revision",
        target_id=revision.id,
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=project.workspace_id,
        detail=f"Approved plan v{revision.version_number} digest={revision.content_digest[:12]}.",
    )
    return revision
