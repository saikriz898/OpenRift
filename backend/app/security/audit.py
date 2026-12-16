"""Tamper-evident hash-chained audit ledger with automatic secret redaction."""

from __future__ import annotations

import hashlib
import json
import threading

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import redact_secrets
from app.db.models import AuditEvent

GENESIS_HASH = "0" * 64
_AUDIT_LOCK = threading.Lock()


def _compute_event_hash(
    sequence_no: int,
    workspace_id: str | None,
    actor_user_id: str | None,
    action: str,
    target_type: str,
    target_id: str,
    outcome: str,
    detail_redacted: str,
    prev_hash: str,
) -> str:
    canonical = json.dumps(
        {
            "sequence_no": sequence_no,
            "workspace_id": workspace_id,
            "actor_user_id": actor_user_id,
            "action": action,
            "target_type": target_type,
            "target_id": target_id,
            "outcome": outcome,
            "detail_redacted": detail_redacted,
            "prev_hash": prev_hash,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def record_audit_event(
    db: Session,
    *,
    action: str,
    target_type: str,
    target_id: str,
    outcome: str,
    actor_user_id: str | None = None,
    workspace_id: str | None = None,
    detail: str = "",
) -> AuditEvent:
    """Append a hash-chained, secret-redacted audit event to the ledger."""
    with _AUDIT_LOCK:
        last = db.execute(
            select(AuditEvent).order_by(AuditEvent.sequence_no.desc()).limit(1)
        ).scalar_one_or_none()
        seq = (last.sequence_no + 1) if last else 1
        prev_hash = last.event_hash if last else GENESIS_HASH
        safe_detail = redact_secrets(detail)
        event_hash = _compute_event_hash(
            sequence_no=seq,
            workspace_id=workspace_id,
            actor_user_id=actor_user_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            outcome=outcome,
            detail_redacted=safe_detail,
            prev_hash=prev_hash,
        )
        event = AuditEvent(
            sequence_no=seq,
            workspace_id=workspace_id,
            actor_user_id=actor_user_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            outcome=outcome,
            detail_redacted=safe_detail,
            prev_hash=prev_hash,
            event_hash=event_hash,
        )
        db.add(event)
        db.flush()
        return event


def verify_audit_chain(db: Session) -> bool:
    """Verify hash-chain integrity across all audit events."""
    events = db.execute(select(AuditEvent).order_by(AuditEvent.sequence_no.asc())).scalars().all()
    expected_prev = GENESIS_HASH
    for idx, ev in enumerate(events, start=1):
        if ev.sequence_no != idx or ev.prev_hash != expected_prev:
            return False
        recomputed = _compute_event_hash(
            sequence_no=ev.sequence_no,
            workspace_id=ev.workspace_id,
            actor_user_id=ev.actor_user_id,
            action=ev.action,
            target_type=ev.target_type,
            target_id=ev.target_id,
            outcome=ev.outcome,
            detail_redacted=ev.detail_redacted,
            prev_hash=ev.prev_hash,
        )
        if ev.event_hash != recomputed:
            return False
        expected_prev = ev.event_hash
    return True
