"""PIA & SEI/AEI/SDI/EBG engineering analysis, diagnosis, and change-impact workflows."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.db.models import Project
from app.intelligence.kg import add_kg_edge
from app.security.audit import record_audit_event


@dataclass(frozen=True)
class EngineeringAnalysisResult:
    project_id: str
    domain: str
    sei_architecture_notes: list[str]
    sdi_design_boundaries: list[str]
    aei_ai_guidance: list[str]
    ebg_build_guidance: list[str]
    change_impact_summary: str
    recommended_agents: list[str]


def run_engineering_analysis(
    db: Session,
    *,
    project: Project,
    actor_user_id: str,
    proposed_change: str = "",
) -> EngineeringAnalysisResult:
    """Execute PIA-coordinated SEI/AEI/SDI/EBG analysis and record KG provenance."""
    domain = project.primary_domain
    sei_notes = [
        f"Enforce modular boundaries and testable contracts for domain '{domain}'.",
        "Preserve immutable UPBI baselines; propose revisions rather than mutating approved plans.",
    ]
    sdi_boundaries = [
        "Separate control plane, persistence, and external provider adapters.",
        "Keep read-only reviewers isolated from write-capable specialists.",
    ]
    aei_guidance = (
        [
            "Apply 5-gate evaluation (schema, accuracy, tool-use, injection, human review).",
            "Enforce token/cost budgets and structured outputs.",
        ]
        if domain == "ai_agents"
        else ["AI capabilities optional; apply only if AI components are explicitly scoped."]
    )
    ebg_guidance = [
        "Run lint, static type checks, and automated tests before any phase gate.",
        "Record provenance and audit events for all consequential actions.",
    ]

    impact = (
        f"Change-impact assessment for '{proposed_change.strip()}': requires regression tests "
        "and reviewer sign-off before baseline update."
        if proposed_change.strip()
        else "No proposed change supplied; baseline analysis only."
    )

    recommended = [
        "pia-engineering-orchestrator",
        "system-architecture-specialist",
        "architecture-code-reviewer",
        "security-privacy-reviewer",
        "qa-evidence-verifier",
    ]
    if domain == "ai_agents":
        recommended.append("ai-engineering-specialist")
    elif domain in ("software_saas",):
        recommended.append("backend-api-database-specialist")

    for agent_id in recommended:
        add_kg_edge(
            db,
            workspace_id=project.workspace_id,
            source_type="project",
            source_id=project.id,
            relation_type="RECOMMENDS_AGENT",
            target_type="agent",
            target_id=agent_id,
            provenance="pia:run_engineering_analysis",
        )

    record_audit_event(
        db,
        action="intelligence.analysis_completed",
        target_type="project",
        target_id=project.id,
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=project.workspace_id,
        detail=f"Completed SEI/AEI/SDI/EBG analysis for domain={domain}.",
    )

    return EngineeringAnalysisResult(
        project_id=project.id,
        domain=domain,
        sei_architecture_notes=sei_notes,
        sdi_design_boundaries=sdi_boundaries,
        aei_ai_guidance=aei_guidance,
        ebg_build_guidance=ebg_guidance,
        change_impact_summary=impact,
        recommended_agents=recommended,
    )
