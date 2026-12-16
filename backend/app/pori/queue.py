"""Durable DB-backed job queue, exponential backoff + jitter, DLQ, and circuit breaker."""

from __future__ import annotations

import json
import random
import threading
import time
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models import PoriJob


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt


class CircuitBreaker:
    """Per-provider circuit breaker (closed -> open -> half_open)."""

    def __init__(self, failure_threshold: int = 3, recovery_timeout_sec: float = 30.0) -> None:
        self.failure_threshold = failure_threshold
        self.recovery_timeout_sec = recovery_timeout_sec
        self._lock = threading.Lock()
        self._failures: dict[str, int] = {}
        self._open_until: dict[str, float] = {}

    def allow_request(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            until = self._open_until.get(key)
            if until is None:
                return True
            if now >= until:
                del self._open_until[key]
                return True  # half-open probe
            return False

    def record_success(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)
            self._open_until.pop(key, None)

    def record_failure(self, key: str) -> bool:
        """Record failure; return True if circuit opened."""
        with self._lock:
            count = self._failures.get(key, 0) + 1
            self._failures[key] = count
            if count >= self.failure_threshold:
                self._open_until[key] = time.monotonic() + self.recovery_timeout_sec
                return True
        return False


def enqueue_job(
    db: Session,
    *,
    workspace_id: str,
    job_type: str,
    idempotency_key: str,
    payload: dict[str, Any],
    max_attempts: int = 3,
) -> tuple[PoriJob, bool]:
    """Idempotently enqueue a durable job; returns (job, created)."""
    existing = db.execute(
        select(PoriJob).where(
            PoriJob.workspace_id == workspace_id,
            PoriJob.idempotency_key == idempotency_key,
        )
    ).scalar_one_or_none()
    if existing is not None:
        return existing, False

    now = datetime.now(UTC)
    job = PoriJob(
        workspace_id=workspace_id,
        job_type=job_type,
        idempotency_key=idempotency_key,
        status="QUEUED",
        payload_json=json.dumps(payload),
        attempts=0,
        max_attempts=max_attempts,
        next_run_at=now,
        created_at=now,
        updated_at=now,
    )
    db.add(job)
    db.flush()
    return job, True


def claim_next_job(
    db: Session,
    *,
    worker_id: str,
    lease_seconds: int = 60,
) -> PoriJob | None:
    """Claim next eligible QUEUED job or reclaim a crashed worker's expired lease."""
    now = datetime.now(UTC)
    stmt = (
        select(PoriJob)
        .where(
            or_(
                (PoriJob.status == "QUEUED") & (PoriJob.next_run_at <= now),
                (PoriJob.status.in_(["CLAIMED", "RUNNING"])) & (PoriJob.lease_expires_at <= now),
            )
        )
        .order_by(PoriJob.created_at.asc())
        .limit(1)
    )
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update(skip_locked=True)

    job = db.execute(stmt).scalar_one_or_none()
    if job is None:
        return None

    job.status = "CLAIMED"
    job.lease_owner = worker_id
    job.lease_expires_at = now + timedelta(seconds=lease_seconds)
    job.attempts += 1
    job.updated_at = now
    db.flush()
    return job


def mark_job_running(db: Session, job: PoriJob, *, worker_id: str, lease_seconds: int = 60) -> None:
    now = datetime.now(UTC)
    job.status = "RUNNING"
    job.lease_owner = worker_id
    job.lease_expires_at = now + timedelta(seconds=lease_seconds)
    job.updated_at = now
    db.flush()


def complete_job(db: Session, job: PoriJob, result: dict[str, Any]) -> None:
    now = datetime.now(UTC)
    job.status = "COMPLETED"
    job.result_json = json.dumps(result)
    job.lease_owner = None
    job.lease_expires_at = None
    job.updated_at = now
    db.flush()


def fail_job(
    db: Session,
    job: PoriJob,
    error_message: str,
    *,
    non_retryable: bool = False,
    base_backoff_sec: float = 2.0,
) -> str:
    """Schedule bounded exponential backoff + jitter retry, or move to DEAD_LETTER."""
    now = datetime.now(UTC)
    job.last_error = error_message[:1000]
    job.lease_owner = None
    job.lease_expires_at = None
    job.updated_at = now

    if non_retryable or job.attempts >= job.max_attempts:
        job.status = "DEAD_LETTER"
        db.flush()
        return "DEAD_LETTER"

    exp = base_backoff_sec * (2 ** max(0, job.attempts - 1))
    jitter = random.uniform(0.0, exp * 0.25)
    job.status = "QUEUED"
    job.next_run_at = now + timedelta(seconds=exp + jitter)
    db.flush()
    return "QUEUED"


def replay_dead_letter_job(db: Session, job: PoriJob) -> PoriJob:
    """Safely reset a DEAD_LETTER job for controlled replay."""
    if job.status != "DEAD_LETTER":
        raise ValueError("Only DEAD_LETTER jobs can be replayed.")
    now = datetime.now(UTC)
    job.status = "QUEUED"
    job.attempts = 0
    job.next_run_at = now
    job.last_error = ""
    job.updated_at = now
    db.flush()
    return job
