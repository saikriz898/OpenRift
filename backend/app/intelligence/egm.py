"""Elephant Gold Memory (EGM): curated, project-scoped memory with secret & chat-dump guards."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import MemoryEntry, Project
from app.security.audit import record_audit_event

_SECRET_PATTERNS = (
    re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"(?i)(?:password|secret_key|api_key|access_token)\s*[:=]\s*['\"]?[^\s'\"]{8,}"),
    re.compile(r"postgresql(?:\+\w+)?://[^:\s]+:[^@\s]+@"),
)
_RAW_CHAT_MARKERS = re.compile(r"(?im)^(?:user|assistant|system)\s*:\s*")
MAX_EGM_CONTENT_LEN = 4000


class MemorySecurityError(ValueError):
    """Raised when a memory entry violates secret or raw-chat-dump guardrails."""


def validate_egm_content(title: str, content: str) -> None:
    """Reject secrets and raw chat dumps before persisting to EGM."""
    combined = f"{title}\n{content}"
    for pat in _SECRET_PATTERNS:
        if pat.search(combined):
            raise MemorySecurityError("EGM rejected entry containing secret or credential pattern.")
    if len(content) > MAX_EGM_CONTENT_LEN:
        raise MemorySecurityError("EGM rejected oversized entry; store curated summaries only.")
    if len(_RAW_CHAT_MARKERS.findall(content)) >= 3:
        raise MemorySecurityError("EGM rejected raw chat-dump transcript.")


def create_memory_entry(
    db: Session,
    *,
    project: Project,
    actor_user_id: str,
    entry_type: str,
    title: str,
    content: str,
    provenance: str,
    sensitivity: str = "internal",
    retention_days: int = 365,
) -> MemoryEntry:
    """Validate and store a curated project-scoped EGM entry (initially 'proposed')."""
    validate_egm_content(title, content)

    # Detect potential conflict with existing approved entry of same title
    existing = (
        db.execute(
            select(MemoryEntry).where(
                MemoryEntry.workspace_id == project.workspace_id,
                MemoryEntry.project_id == project.id,
                MemoryEntry.title == title.strip(),
                MemoryEntry.approval_status == "approved",
            )
        )
        .scalars()
        .all()
    )
    for prev in existing:
        if prev.content != content.strip():
            prev.approval_status = "stale"

    entry = MemoryEntry(
        workspace_id=project.workspace_id,
        project_id=project.id,
        entry_type=entry_type,
        title=title.strip(),
        content=content.strip(),
        provenance=provenance.strip(),
        sensitivity=sensitivity,
        approval_status="proposed",
        retention_days=retention_days,
        expires_at=datetime.now(UTC) + timedelta(days=retention_days),
        created_by=actor_user_id,
    )
    db.add(entry)
    db.flush()
    record_audit_event(
        db,
        action="egm.entry_proposed",
        target_type="memory_entry",
        target_id=entry.id,
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=project.workspace_id,
        detail=f"Proposed EGM {entry_type} entry '{entry.title}'.",
    )
    return entry


def approve_memory_entry(
    db: Session,
    *,
    entry: MemoryEntry,
    actor_user_id: str,
) -> MemoryEntry:
    """Promote a proposed EGM entry to approved."""
    entry.approval_status = "approved"
    entry.approved_by = actor_user_id
    record_audit_event(
        db,
        action="egm.entry_approved",
        target_type="memory_entry",
        target_id=entry.id,
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=entry.workspace_id,
        detail=f"Approved EGM entry '{entry.title}'.",
    )
    return entry
