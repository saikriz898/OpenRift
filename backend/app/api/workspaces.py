"""Workspace management, RBAC membership, and tenant-isolated audit endpoints."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AuditEvent, Membership, User, Workspace
from app.security.audit import record_audit_event
from app.security.rbac import (
    Permission,
    Principal,
    Role,
    get_current_principal,
    get_db,
    require_workspace_permission,
)

router = APIRouter(prefix="/api/v1/workspaces", tags=["workspaces"])


class CreateWorkspaceRequest(BaseModel):
    slug: str = Field(min_length=2, max_length=80, pattern=r"^[a-z0-9-]+$")
    name: str = Field(min_length=1, max_length=160)


class UpdateWorkspaceRequest(BaseModel):
    name: str = Field(min_length=1, max_length=160)


class AddMemberRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    role: Role


class WorkspaceResponse(BaseModel):
    id: str
    slug: str
    name: str
    role: str
    is_local_default: bool


class MemberResponse(BaseModel):
    user_id: str
    email: str
    display_name: str
    role: str


class AuditEventResponse(BaseModel):
    id: str
    sequence_no: int
    action: str
    target_type: str
    target_id: str
    outcome: str
    detail_redacted: str
    event_hash: str
    created_at: datetime


@router.post("", response_model=WorkspaceResponse, status_code=status.HTTP_201_CREATED)
def create_workspace(
    payload: CreateWorkspaceRequest,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
) -> WorkspaceResponse:
    """Create a new workspace owned by the authenticated principal."""
    existing = db.execute(
        select(Workspace).where(Workspace.slug == payload.slug)
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Workspace slug already exists."
        )

    ws = Workspace(
        slug=payload.slug,
        name=payload.name.strip(),
        owner_id=principal.user.id,
        is_local_default=False,
    )
    db.add(ws)
    db.flush()
    db.add(Membership(workspace_id=ws.id, user_id=principal.user.id, role=Role.OWNER.value))
    record_audit_event(
        db,
        action="workspace.create",
        target_type="workspace",
        target_id=ws.id,
        outcome="success",
        actor_user_id=principal.user.id,
        workspace_id=ws.id,
        detail=f"Created workspace {ws.slug}.",
    )
    db.commit()
    return WorkspaceResponse(
        id=ws.id,
        slug=ws.slug,
        name=ws.name,
        role=Role.OWNER.value,
        is_local_default=ws.is_local_default,
    )


@router.get("", response_model=list[WorkspaceResponse])
def list_workspaces(
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
) -> list[WorkspaceResponse]:
    """List only workspaces where the principal holds an active membership."""
    rows = db.execute(
        select(Workspace, Membership.role)
        .join(Membership, Membership.workspace_id == Workspace.id)
        .where(Membership.user_id == principal.user.id)
        .order_by(Workspace.created_at.asc())
    ).all()
    return [
        WorkspaceResponse(
            id=ws.id,
            slug=ws.slug,
            name=ws.name,
            role=role,
            is_local_default=ws.is_local_default,
        )
        for ws, role in rows
    ]


@router.get("/{workspace_id}", response_model=WorkspaceResponse)
def get_workspace(
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.WORKSPACE_READ)
    ),
) -> WorkspaceResponse:
    """Retrieve a workspace after server-side membership and permission check."""
    _, ws, membership = ctx
    return WorkspaceResponse(
        id=ws.id,
        slug=ws.slug,
        name=ws.name,
        role=membership.role,
        is_local_default=ws.is_local_default,
    )


@router.patch("/{workspace_id}", response_model=WorkspaceResponse)
def update_workspace(
    payload: UpdateWorkspaceRequest,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.WORKSPACE_WRITE)
    ),
    db: Session = Depends(get_db),
) -> WorkspaceResponse:
    """Update workspace metadata (requires write permission)."""
    principal, ws, membership = ctx
    ws_db = db.execute(select(Workspace).where(Workspace.id == ws.id)).scalar_one()
    ws_db.name = payload.name.strip()
    record_audit_event(
        db,
        action="workspace.update",
        target_type="workspace",
        target_id=ws.id,
        outcome="success",
        actor_user_id=principal.user.id,
        workspace_id=ws.id,
        detail="Updated workspace name.",
    )
    db.commit()
    return WorkspaceResponse(
        id=ws_db.id,
        slug=ws_db.slug,
        name=ws_db.name,
        role=membership.role,
        is_local_default=ws_db.is_local_default,
    )


@router.post(
    "/{workspace_id}/members", response_model=MemberResponse, status_code=status.HTTP_201_CREATED
)
def add_workspace_member(
    payload: AddMemberRequest,
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.MEMBER_MANAGE)
    ),
    db: Session = Depends(get_db),
) -> MemberResponse:
    """Add a user to a workspace with an RBAC role (requires member:manage)."""
    principal, ws, _ = ctx
    if payload.role == Role.OWNER:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot assign owner role directly."
        )

    target_user = db.execute(
        select(User).where(User.email == payload.email.strip().lower(), User.is_active.is_(True))
    ).scalar_one_or_none()
    if target_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target user not found.")

    existing = db.execute(
        select(Membership).where(
            Membership.workspace_id == ws.id, Membership.user_id == target_user.id
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="User is already a workspace member."
        )

    db.add(Membership(workspace_id=ws.id, user_id=target_user.id, role=payload.role.value))
    record_audit_event(
        db,
        action="workspace.member_added",
        target_type="user",
        target_id=target_user.id,
        outcome="success",
        actor_user_id=principal.user.id,
        workspace_id=ws.id,
        detail=f"Assigned role {payload.role.value}.",
    )
    db.commit()
    return MemberResponse(
        user_id=target_user.id,
        email=target_user.email,
        display_name=target_user.display_name,
        role=payload.role.value,
    )


@router.get("/{workspace_id}/audit-events", response_model=list[AuditEventResponse])
def list_audit_events(
    ctx: tuple[Principal, Workspace, Membership] = Depends(
        require_workspace_permission(Permission.AUDIT_READ)
    ),
    db: Session = Depends(get_db),
) -> list[AuditEventResponse]:
    """List tenant-scoped audit events (requires audit:read)."""
    _, ws, _ = ctx
    events = (
        db.execute(
            select(AuditEvent)
            .where(AuditEvent.workspace_id == ws.id)
            .order_by(AuditEvent.sequence_no.asc())
        )
        .scalars()
        .all()
    )
    return [
        AuditEventResponse(
            id=ev.id,
            sequence_no=ev.sequence_no,
            action=ev.action,
            target_type=ev.target_type,
            target_id=ev.target_id,
            outcome=ev.outcome,
            detail_redacted=ev.detail_redacted,
            event_hash=ev.event_hash,
            created_at=ev.created_at,
        )
        for ev in events
    ]
