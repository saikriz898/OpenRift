"""Adaptive domain playbooks for UPBI across software, AI, hardware, IoT, research, and business."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ProjectMode(StrEnum):
    """Four canonical OpenRift planning modes."""

    NEW = "new"
    EXISTING = "existing"
    UPGRADE = "upgrade"
    RECOVERY = "recovery"


@dataclass(frozen=True)
class DomainPlaybook:
    """Domain-specific planning structure (never forces software-only workflows)."""

    playbook_id: str
    domain: str
    aliases: tuple[str, ...]
    architecture_guidance: str
    milestone_templates: tuple[tuple[str, str, str], ...]
    default_test_strategy: tuple[str, ...]
    default_risks: tuple[tuple[str, str, str, str], ...]
    requires_human_expert_gate: bool = False


PLAYBOOKS: dict[str, DomainPlaybook] = {
    "software_saas": DomainPlaybook(
        playbook_id="pb-software-saas-v1",
        domain="software_saas",
        aliases=("software", "web", "saas", "api", "backend", "frontend", "mobile"),
        architecture_guidance=(
            "Modular service boundaries, typed contracts, RBAC, and automated CI."
        ),
        milestone_templates=(
            (
                "Architecture & Contracts",
                "Define domain boundaries and API schemas.",
                "ADR + schema approved",
            ),
            (
                "Core Implementation & Tests",
                "Implement modules with unit/integration coverage.",
                "All tests green",
            ),
            (
                "Security & Release Readiness",
                "Verify auth, secret hygiene, and rollback plan.",
                "Release gate passed",
            ),
        ),
        default_test_strategy=(
            "Unit & contract tests",
            "RBAC & tenant isolation tests",
            "CI lint & typecheck",
        ),
        default_risks=(
            ("Scope creep", "medium", "medium", "Enforce immutable approved baseline."),
            ("Auth/tenant bypass", "high", "low", "Server-side RBAC + negative isolation tests."),
        ),
    ),
    "ai_agents": DomainPlaybook(
        playbook_id="pb-ai-agents-v1",
        domain="ai_agents",
        aliases=("ai", "llm", "rag", "agent", "agents", "ml", "deep_learning"),
        architecture_guidance=(
            "Bounded tool scopes, structured outputs, eval datasets, and injection isolation."
        ),
        milestone_templates=(
            (
                "Task & Eval Dataset Spec",
                "Define accuracy rubrics, failure modes, and safety boundaries.",
                "Eval spec approved",
            ),
            (
                "Orchestration & Guardrails",
                "Implement typed tool contracts, budgets, and redaction.",
                "Guardrail tests pass",
            ),
            (
                "Benchmark & Human Sign-Off",
                "Run regression evals and human review before activation.",
                "Eval thresholds met",
            ),
        ),
        default_test_strategy=(
            "Output schema conformance",
            "Prompt-injection & boundary suite",
            "Benchmark accuracy eval",
        ),
        default_risks=(
            (
                "Hallucinated claims",
                "high",
                "medium",
                "Require evidence citations and schema validation.",
            ),
            (
                "Unbounded token/cost loop",
                "medium",
                "medium",
                "Enforce hard token and timeout limits.",
            ),
        ),
        requires_human_expert_gate=True,
    ),
    "hardware_iot": DomainPlaybook(
        playbook_id="pb-hardware-iot-v1",
        domain="hardware_iot",
        aliases=("hardware", "embedded", "iot", "robotics", "electronics", "pcb", "mechanical"),
        architecture_guidance=(
            "Hardware-software co-design: power/thermal budgets, BOM provenance, and safety gates."
        ),
        milestone_templates=(
            (
                "Requirements, BOM & Schematic Review",
                "Finalize electrical/mechanical specs, tolerances, and BOM.",
                "Licensed engineer sign-off",
            ),
            (
                "Prototype Bring-Up & Bench Validation",
                "Verify power rails, firmware HAL, and thermal/EMC limits.",
                "Bench test logs verified",
            ),
            (
                "DFM, Safety & Compliance Gate",
                "Complete failure-mode analysis (FMEA) and regulatory prep.",
                "Safety & compliance gate passed",
            ),
        ),
        default_test_strategy=(
            "Hardware-in-the-loop (HIL) bench tests",
            "Thermal & power stress tests",
            "Safety interlock & FMEA verification",
        ),
        default_risks=(
            (
                "Component lead-time / supply disruption",
                "high",
                "medium",
                "Qualify alternate parts in BOM.",
            ),
            (
                "Physical safety / thermal fault",
                "critical",
                "low",
                "Hardware watchdog + mandatory PE sign-off.",
            ),
        ),
        requires_human_expert_gate=True,
    ),
    "research_science": DomainPlaybook(
        playbook_id="pb-research-science-v1",
        domain="research_science",
        aliases=(
            "research",
            "science",
            "scientific",
            "biotech",
            "chemical",
            "mathematics",
            "data_science",
        ),
        architecture_guidance=(
            "Reproducible protocol, versioned datasets, pre-registration, and peer review."
        ),
        milestone_templates=(
            (
                "Hypothesis & Protocol Design",
                "Document hypotheses, controls, variables, and ethics/safety.",
                "Protocol peer-reviewed",
            ),
            (
                "Controlled Execution & Data Capture",
                "Run experiments with immutable raw-data provenance.",
                "Reproducibility checksums verified",
            ),
            (
                "Statistical Analysis & Peer Review",
                "Validate significance, limitations, and publication artifacts.",
                "Independent peer sign-off",
            ),
        ),
        default_test_strategy=(
            "Seeded reproducibility checks",
            "Sensitivity & negative-control checks",
            "Independent peer review",
        ),
        default_risks=(
            (
                "Non-reproducible results",
                "high",
                "medium",
                "Pin environment, seeds, and raw dataset hashes.",
            ),
            ("Confounding variables / bias", "high", "medium", "Pre-register analysis criteria."),
        ),
        requires_human_expert_gate=True,
    ),
    "business_ops": DomainPlaybook(
        playbook_id="pb-business-ops-v1",
        domain="business_ops",
        aliases=("business", "operations", "process", "product", "ecommerce", "manufacturing"),
        architecture_guidance=(
            "Process mapping, measurable SLAs, compliance controls, and phased rollout."
        ),
        milestone_templates=(
            (
                "Process Mapping & SLA Baseline",
                "Define stakeholders, current bottlenecks, and target KPIs.",
                "Stakeholder sign-off",
            ),
            (
                "SOPs, Controls & Pilot Rollout",
                "Execute controlled pilot with auditability and rollback.",
                "Pilot SLA targets met",
            ),
            (
                "Operational Handover & Monitoring",
                "Train operators and establish ongoing KPI reviews.",
                "Operations sign-off",
            ),
        ),
        default_test_strategy=(
            "Pilot SLA & throughput validation",
            "Compliance & audit trail check",
            "Rollback drill",
        ),
        default_risks=(
            (
                "Operational disruption during cutover",
                "medium",
                "medium",
                "Phased pilot with documented fallback.",
            ),
            ("Unclear ownership", "medium", "medium", "Explicit RACI and approval gates."),
        ),
        requires_human_expert_gate=True,
    ),
}


def resolve_playbook(primary_domain: str, summary: str = "") -> DomainPlaybook:
    """Select the most appropriate domain playbook based on declared domain and context."""
    normalized = primary_domain.strip().lower().replace("-", "_").replace(" ", "_")
    if normalized in PLAYBOOKS:
        return PLAYBOOKS[normalized]
    haystack = f"{normalized} {summary.lower()}"
    for pb in PLAYBOOKS.values():
        if any(alias in haystack for alias in pb.aliases):
            return pb
    return PLAYBOOKS["software_saas"]
