"""RBAC, tenant isolation, and hybrid local-first principal resolution."""

from __future__ import annotations

from collections.abc import Callable, Generator
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_token
from app.db.models import AuthSession, Membership, User, Workspace
from app.security.audit import record_audit_event


class Role(StrEnum):
    """Workspace membership roles."""

    VIEWER = "viewer"
    EDITOR = "editor"
    ADMIN = "admin"
    OWNER = "owner"


class Permission(StrEnum):
    """Granular read-only and write-capable permissions for API, MCP, SDK, and agents."""

    WORKSPACE_READ = "workspace:read"
    WORKSPACE_WRITE = "workspace:write"
    WORKSPACE_ADMIN = "workspace:admin"
    MEMBER_READ = "member:read"
    MEMBER_MANAGE = "member:manage"
    AUDIT_READ = "audit:read"
    PLAN_READ = "plan:read"
    PLAN_WRITE = "plan:write"
    MCP_READ = "mcp:read"
    MCP_WRITE = "mcp:write"


ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.VIEWER: frozenset(
        {
            Permission.WORKSPACE_READ,
            Permission.MEMBER_READ,
            Permission.PLAN_READ,
            Permission.MCP_READ,
        }
    ),
    Role.EDITOR: frozenset(
        {
            Permission.WORKSPACE_READ,
            Permission.MEMBER_READ,
            Permission.PLAN_READ,
            Permission.PLAN_WRITE,
            Permission.MCP_READ,
            Permission.MCP_WRITE,
            Permission.WORKSPACE_WRITE,
        }
    ),
    Role.ADMIN: frozenset(
        {
            Permission.WORKSPACE_READ,
            Permission.WORKSPACE_WRITE,
            Permission.MEMBER_READ,
            Permission.MEMBER_MANAGE,
            Permission.AUDIT_READ,
            Permission.PLAN_READ,
            Permission.PLAN_WRITE,
            Permission.MCP_READ,
            Permission.MCP_WRITE,
        }
    ),
    Role.OWNER: frozenset(Permission),
}


@dataclass(frozen=True)
class Principal:
    """Authenticated user or local-first default principal."""

    user: User
    auth_method: str
    session_id: str | None = None


def get_db(request: Request) -> Generator[Session, None, None]:
    """FastAPI dependency yielding a SQLAlchemy session."""
    session: Session = request.app.state.session_factory()
    try:
        yield session
    finally:
        session.close()


def ensure_local_first_identity(db: Session) -> tuple[User, Workspace]:
    """Ensure a single-user local default user and workspace exist for local_first mode."""
    user = db.execute(select(User).where(User.is_local_default.is_(True))).scalar_one_or_none()
    if user is None:
        user = User(
            email="local@openrift.invalid",
            display_name="Local OpenRift User",
            password_hash=None,
            is_active=True,
            is_local_default=True,
        )
        db.add(user)
        db.flush()

    ws = db.execute(
        select(Workspace).where(Workspace.is_local_default.is_(True))
    ).scalar_one_or_none()
    if ws is None:
        ws = Workspace(
            slug="local-default",
            name="Local Workspace",
            owner_id=user.id,
            is_local_default=True,
        )
        db.add(ws)
        db.flush()
        db.add(Membership(workspace_id=ws.id, user_id=user.id, role=Role.OWNER.value))
        record_audit_event(
            db,
            action="local_identity.initialized",
            target_type="workspace",
            target_id=ws.id,
            outcome="success",
            actor_user_id=user.id,
            workspace_id=ws.id,
            detail="Initialized local-first default user and workspace.",
        )
        db.commit()
    return user, ws


def _extract_bearer(request: Request) -> str | None:
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None
    token = auth_header.removeprefix("Bearer ").strip()
    return token or None


def get_current_principal(
    request: Request,
    db: Session = Depends(get_db),
) -> Principal:
    """Resolve authenticated principal in hosted mode or local default in local_first mode."""
    settings = request.app.state.settings
    token = _extract_bearer(request)

    if token is not None:
        token_digest = hash_token(token)
        sess = db.execute(
            select(AuthSession).where(AuthSession.token_hash == token_digest)
        ).scalar_one_or_none()
        now = datetime.now(UTC)
        if sess is None or sess.revoked_at is not None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or revoked session."
            )
        expires = sess.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=UTC)
        if expires <= now:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired.")
        user = db.execute(
            select(User).where(User.id == sess.user_id, User.is_active.is_(True))
        ).scalar_one_or_none()
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive or missing."
            )
        return Principal(user=user, auth_method="bearer_session", session_id=sess.id)

    if settings.auth_mode == "local_first":
        local_user, _ = ensure_local_first_identity(db)
        return Principal(user=local_user, auth_method="local_first")

    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")


def require_workspace_permission(
    permission: Permission,
) -> Callable[..., tuple[Principal, Workspace, Membership]]:
    """Enforce server-side workspace membership and RBAC permission."""

    def _dependency(
        workspace_id: str,
        principal: Principal = Depends(get_current_principal),
        db: Session = Depends(get_db),
    ) -> tuple[Principal, Workspace, Membership]:
        ws = db.execute(select(Workspace).where(Workspace.id == workspace_id)).scalar_one_or_none()
        membership = db.execute(
            select(Membership).where(
                Membership.workspace_id == workspace_id,
                Membership.user_id == principal.user.id,
            )
        ).scalar_one_or_none()

        if ws is None or membership is None:
            record_audit_event(
                db,
                action="workspace.access_denied",
                target_type="workspace",
                target_id=workspace_id,
                outcome="denied",
                actor_user_id=principal.user.id,
                workspace_id=None,
                detail=f"Denied {permission.value}: missing workspace or membership.",
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Workspace access denied."
            )

        try:
            role = Role(membership.role)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Invalid membership role."
            ) from exc

        if permission not in ROLE_PERMISSIONS[role]:
            record_audit_event(
                db,
                action="workspace.permission_denied",
                target_type="workspace",
                target_id=workspace_id,
                outcome="denied",
                actor_user_id=principal.user.id,
                workspace_id=workspace_id,
                detail=f"Role {role.value} lacks permission {permission.value}.",
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient workspace permissions."
            )

        return principal, ws, membership

    return _dependency
