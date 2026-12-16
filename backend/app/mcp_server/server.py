"""Official Python MCP SDK server exposing governed OpenRift capabilities."""

from __future__ import annotations

import contextvars
import hashlib
import json
import secrets
import threading
import time
from typing import Any

from mcp.server.fastmcp import FastMCP
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.models import (
    AgentDefinition,
    Membership,
    MemoryEntry,
    PlanMilestone,
    PlanRequirement,
    PlanRevision,
    PlanRisk,
    PlanTask,
    Project,
    SkillDefinition,
    User,
    Workspace,
)
from app.intelligence.kg import query_kg_edges
from app.intelligence.registries import seed_default_registries
from app.intelligence.workflows import run_engineering_analysis
from app.security.audit import record_audit_event
from app.security.rbac import (
    ROLE_PERMISSIONS,
    Permission,
    Role,
    ensure_local_first_identity,
)
from app.upbi.playbooks import ProjectMode, resolve_playbook

mcp_actor_user_id_ctx: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "mcp_actor_user_id", default=None
)


class McpAuthorizationError(PermissionError):
    """Raised when an MCP caller lacks workspace membership, permission, or bound approval."""


class McpApprovalStore:
    """Single-use, parameter-bound, short-lived approval token store (prevents replay)."""

    def __init__(self, ttl_seconds: int = 300) -> None:
        self._ttl = ttl_seconds
        self._lock = threading.Lock()
        self._tokens: dict[str, tuple[str, float]] = {}

    @staticmethod
    def _binding_digest(
        user_id: str,
        workspace_id: str,
        operation: str,
        params: dict[str, Any],
    ) -> str:
        canonical = json.dumps(
            {
                "user_id": user_id,
                "workspace_id": workspace_id,
                "operation": operation,
                "params": params,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def issue(
        self,
        *,
        user_id: str,
        workspace_id: str,
        operation: str,
        params: dict[str, Any],
    ) -> str:
        token = f"or_apr_{secrets.token_urlsafe(24)}"
        digest = self._binding_digest(user_id, workspace_id, operation, params)
        with self._lock:
            self._tokens[token] = (digest, time.monotonic() + self._ttl)
        return token

    def consume(
        self,
        *,
        approval_token: str,
        user_id: str,
        workspace_id: str,
        operation: str,
        params: dict[str, Any],
    ) -> None:
        if not approval_token:
            raise McpAuthorizationError("Missing bound approval_token for consequential MCP write.")
        expected = self._binding_digest(user_id, workspace_id, operation, params)
        now = time.monotonic()
        with self._lock:
            entry = self._tokens.pop(approval_token, None)
        if entry is None:
            raise McpAuthorizationError("Invalid or already-consumed approval_token.")
        digest, expires_at = entry
        if now > expires_at:
            raise McpAuthorizationError("Expired approval_token.")
        if digest != expected:
            raise McpAuthorizationError(
                "approval_token does not match caller, workspace, operation, or parameters."
            )


def _authorize_mcp_workspace(
    db: Session,
    *,
    workspace_id: str,
    user: User,
    permission: Permission,
) -> Workspace:
    ws = db.execute(select(Workspace).where(Workspace.id == workspace_id)).scalar_one_or_none()
    membership = db.execute(
        select(Membership).where(
            Membership.workspace_id == workspace_id,
            Membership.user_id == user.id,
        )
    ).scalar_one_or_none()
    if ws is None or membership is None:
        record_audit_event(
            db,
            action="mcp.access_denied",
            target_type="workspace",
            target_id=workspace_id,
            outcome="denied",
            actor_user_id=user.id,
            detail=f"MCP denied {permission.value}: missing workspace or membership.",
        )
        db.commit()
        raise McpAuthorizationError("Workspace access denied.")
    role = Role(membership.role)
    if permission not in ROLE_PERMISSIONS[role]:
        record_audit_event(
            db,
            action="mcp.permission_denied",
            target_type="workspace",
            target_id=workspace_id,
            outcome="denied",
            actor_user_id=user.id,
            workspace_id=workspace_id,
            detail=f"MCP role {role.value} lacks {permission.value}.",
        )
        db.commit()
        raise McpAuthorizationError("Insufficient workspace permissions for MCP tool.")
    return ws


def create_mcp_server(
    session_factory: sessionmaker[Session],
    settings: Settings,
    actor_user_resolver: Any = None,
    approval_store: McpApprovalStore | None = None,
) -> FastMCP:
    """Create a configured FastMCP server bound to OpenRift services and RBAC."""
    mcp = FastMCP("OpenRift", json_response=True, streamable_http_path="/")
    approvals = approval_store or McpApprovalStore()

    def _resolve_actor(db: Session) -> User:
        if actor_user_resolver is not None:
            resolved: User = actor_user_resolver(db)
            return resolved
        ctx_uid = mcp_actor_user_id_ctx.get()
        if ctx_uid is not None:
            user = db.execute(
                select(User).where(User.id == ctx_uid, User.is_active.is_(True))
            ).scalar_one_or_none()
            if user is not None:
                return user
        if settings.auth_mode == "local_first":
            local_user, _ = ensure_local_first_identity(db)
            return local_user
        raise McpAuthorizationError("Hosted MCP requires an authenticated user.")

    @mcp.tool(name="openrift_list_projects")
    def openrift_list_projects(
        workspace_id: str,
        limit: int = 20,
        offset: int = 0,
    ) -> dict[str, Any]:
        """List UPBI projects inside an authorized workspace (read-only)."""
        with session_factory() as db:
            user = _resolve_actor(db)
            _authorize_mcp_workspace(
                db, workspace_id=workspace_id, user=user, permission=Permission.MCP_READ
            )
            rows = (
                db.execute(
                    select(Project)
                    .where(Project.workspace_id == workspace_id)
                    .order_by(Project.created_at.asc())
                    .limit(max(1, min(limit, 100)))
                    .offset(max(0, offset))
                )
                .scalars()
                .all()
            )
            return {
                "projects": [
                    {
                        "id": p.id,
                        "slug": p.slug,
                        "name": p.name,
                        "mode": p.mode,
                        "primary_domain": p.primary_domain,
                        "status": p.status,
                    }
                    for p in rows
                ]
            }

    @mcp.tool(name="openrift_get_plan")
    def openrift_get_plan(
        workspace_id: str,
        project_id: str,
        revision_id: str,
    ) -> dict[str, Any]:
        """Retrieve UPBI requirements, milestones, tasks, and risks (read-only)."""
        with session_factory() as db:
            user = _resolve_actor(db)
            _authorize_mcp_workspace(
                db, workspace_id=workspace_id, user=user, permission=Permission.MCP_READ
            )
            proj = db.execute(
                select(Project).where(
                    Project.id == project_id, Project.workspace_id == workspace_id
                )
            ).scalar_one_or_none()
            rev = db.execute(
                select(PlanRevision).where(
                    PlanRevision.id == revision_id, PlanRevision.project_id == project_id
                )
            ).scalar_one_or_none()
            if proj is None or rev is None:
                raise ValueError("Project or plan revision not found.")
            reqs = (
                db.execute(
                    select(PlanRequirement).where(PlanRequirement.plan_revision_id == rev.id)
                )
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
            tasks = (
                db.execute(select(PlanTask).where(PlanTask.plan_revision_id == rev.id))
                .scalars()
                .all()
            )
            risks = (
                db.execute(select(PlanRisk).where(PlanRisk.plan_revision_id == rev.id))
                .scalars()
                .all()
            )
            return {
                "id": rev.id,
                "version_number": rev.version_number,
                "status": rev.status,
                "is_immutable": rev.is_immutable,
                "requirements": [{"code": r.code, "title": r.title} for r in reqs],
                "milestones": [
                    {"sequence_no": m.sequence_no, "title": m.title} for m in milestones
                ],
                "tasks": [{"code": t.code, "title": t.title} for t in tasks],
                "risks": [{"code": rk.code, "title": rk.title} for rk in risks],
            }

    @mcp.tool(name="openrift_list_agents")
    def openrift_list_agents(workspace_id: str, category: str | None = None) -> dict[str, Any]:
        """List registered OpenRift V1.0 agents (read-only)."""
        with session_factory() as db:
            user = _resolve_actor(db)
            _authorize_mcp_workspace(
                db, workspace_id=workspace_id, user=user, permission=Permission.MCP_READ
            )
            seed_default_registries(db)
            stmt = select(AgentDefinition)
            if category:
                stmt = stmt.where(AgentDefinition.category == category)
            rows = db.execute(stmt.order_by(AgentDefinition.agent_id.asc())).scalars().all()
            return {
                "agents": [
                    {
                        "agent_id": r.agent_id,
                        "version": r.version,
                        "category": r.category,
                        "lifecycle_status": r.lifecycle_status,
                    }
                    for r in rows
                ]
            }

    @mcp.tool(name="openrift_list_skills")
    def openrift_list_skills(workspace_id: str, domain: str | None = None) -> dict[str, Any]:
        """List registered OpenRift skills (read-only)."""
        with session_factory() as db:
            user = _resolve_actor(db)
            _authorize_mcp_workspace(
                db, workspace_id=workspace_id, user=user, permission=Permission.MCP_READ
            )
            seed_default_registries(db)
            stmt = select(SkillDefinition)
            if domain:
                stmt = stmt.where(SkillDefinition.domain == domain)
            rows = db.execute(stmt.order_by(SkillDefinition.skill_id.asc())).scalars().all()
            return {
                "skills": [
                    {
                        "skill_id": r.skill_id,
                        "version": r.version,
                        "domain": r.domain,
                        "maturity_status": r.maturity_status,
                    }
                    for r in rows
                ]
            }

    @mcp.tool(name="openrift_query_kg")
    def openrift_query_kg(
        workspace_id: str,
        source_id: str | None = None,
        relation_type: str | None = None,
    ) -> dict[str, Any]:
        """Query relational Knowledge Graph edges in an authorized workspace (read-only)."""
        with session_factory() as db:
            user = _resolve_actor(db)
            _authorize_mcp_workspace(
                db, workspace_id=workspace_id, user=user, permission=Permission.MCP_READ
            )
            edges = query_kg_edges(
                db, workspace_id=workspace_id, source_id=source_id, relation_type=relation_type
            )
            return {
                "edges": [
                    {
                        "source_id": e.source_id,
                        "relation_type": e.relation_type,
                        "target_id": e.target_id,
                        "provenance": e.provenance,
                    }
                    for e in edges
                ]
            }

    @mcp.tool(name="openrift_list_memory")
    def openrift_list_memory(workspace_id: str, project_id: str) -> dict[str, Any]:
        """Retrieve curated project-scoped EGM entries (read-only)."""
        with session_factory() as db:
            user = _resolve_actor(db)
            _authorize_mcp_workspace(
                db, workspace_id=workspace_id, user=user, permission=Permission.MCP_READ
            )
            rows = (
                db.execute(
                    select(MemoryEntry).where(
                        MemoryEntry.workspace_id == workspace_id,
                        MemoryEntry.project_id == project_id,
                    )
                )
                .scalars()
                .all()
            )
            return {
                "entries": [
                    {
                        "id": r.id,
                        "entry_type": r.entry_type,
                        "title": r.title,
                        "approval_status": r.approval_status,
                        "sensitivity": r.sensitivity,
                    }
                    for r in rows
                ]
            }

    @mcp.tool(name="openrift_create_project")
    def openrift_create_project(
        workspace_id: str,
        slug: str,
        name: str,
        mode: str,
        primary_domain: str,
        summary: str,
        approval_token: str = "",
    ) -> dict[str, Any]:
        """Create a UPBI project (requires MCP_WRITE + single-use bound approval_token)."""
        with session_factory() as db:
            user = _resolve_actor(db)
            _authorize_mcp_workspace(
                db, workspace_id=workspace_id, user=user, permission=Permission.MCP_WRITE
            )
            params = {
                "slug": slug,
                "name": name,
                "mode": mode,
                "primary_domain": primary_domain,
                "summary": summary,
            }
            try:
                approvals.consume(
                    approval_token=approval_token,
                    user_id=user.id,
                    workspace_id=workspace_id,
                    operation="openrift_create_project",
                    params=params,
                )
            except McpAuthorizationError as exc:
                record_audit_event(
                    db,
                    action="mcp.approval_denied",
                    target_type="mcp_tool",
                    target_id="openrift_create_project",
                    outcome="denied",
                    actor_user_id=user.id,
                    workspace_id=workspace_id,
                    detail=str(exc),
                )
                db.commit()
                raise

            pb = resolve_playbook(primary_domain, summary)
            proj = Project(
                workspace_id=workspace_id,
                slug=slug,
                name=name.strip(),
                mode=ProjectMode(mode).value,
                primary_domain=pb.domain,
                secondary_domains_json="[]",
                summary=summary.strip(),
                status="intake",
                created_by=user.id,
            )
            db.add(proj)
            db.flush()
            record_audit_event(
                db,
                action="mcp.project_created",
                target_type="project",
                target_id=proj.id,
                outcome="success",
                actor_user_id=user.id,
                workspace_id=workspace_id,
                detail=f"Created project {proj.slug} via MCP with bound approval.",
            )
            db.commit()
            return {"id": proj.id, "slug": proj.slug, "playbook_id": pb.playbook_id}

    @mcp.tool(name="openrift_run_engineering_analysis")
    def openrift_run_engineering_analysis(
        workspace_id: str,
        project_id: str,
        proposed_change: str = "",
        approval_token: str = "",
    ) -> dict[str, Any]:
        """Run PIA engineering analysis (requires MCP_WRITE + single-use bound approval_token)."""
        with session_factory() as db:
            user = _resolve_actor(db)
            _authorize_mcp_workspace(
                db, workspace_id=workspace_id, user=user, permission=Permission.MCP_WRITE
            )
            params = {"project_id": project_id, "proposed_change": proposed_change}
            try:
                approvals.consume(
                    approval_token=approval_token,
                    user_id=user.id,
                    workspace_id=workspace_id,
                    operation="openrift_run_engineering_analysis",
                    params=params,
                )
            except McpAuthorizationError as exc:
                record_audit_event(
                    db,
                    action="mcp.approval_denied",
                    target_type="mcp_tool",
                    target_id="openrift_run_engineering_analysis",
                    outcome="denied",
                    actor_user_id=user.id,
                    workspace_id=workspace_id,
                    detail=str(exc),
                )
                db.commit()
                raise

            proj = db.execute(
                select(Project).where(
                    Project.id == project_id, Project.workspace_id == workspace_id
                )
            ).scalar_one_or_none()
            if proj is None:
                raise ValueError("Project not found.")
            res = run_engineering_analysis(
                db, project=proj, actor_user_id=user.id, proposed_change=proposed_change
            )
            db.commit()
            return {
                "project_id": res.project_id,
                "domain": res.domain,
                "recommended_agents": res.recommended_agents,
                "change_impact_summary": res.change_impact_summary,
            }

    @mcp.resource("openrift://v1/status")
    def resource_status() -> str:
        """OpenRift MCP server status metadata."""
        return json.dumps(
            {
                "service": settings.app_name,
                "version": settings.app_version,
                "auth_mode": settings.auth_mode,
            }
        )

    @mcp.prompt(name="openrift_plan_review_prompt")
    def plan_review_prompt(project_name: str, domain: str) -> str:
        """Structured prompt template for reviewing an OpenRift UPBI plan."""
        return (
            f"Review the UPBI plan for '{project_name}' (domain: {domain}). "
            "Verify epistemic separation (facts vs assumptions), risks, and exit criteria."
        )

    return mcp
