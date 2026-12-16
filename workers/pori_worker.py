"""Independent PORI worker process (deployable separately from monitored apps)."""

from __future__ import annotations

import json
import logging
import signal
import sys
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.logging import configure_logging  # noqa: E402
from app.db.session import build_engine, build_session_factory  # noqa: E402
from app.pori.queue import (  # noqa: E402
    CircuitBreaker,
    claim_next_job,
    complete_job,
    fail_job,
    mark_job_running,
)

logger = logging.getLogger("openrift.pori.worker")
JobHandler = Callable[[Session, dict[str, Any]], dict[str, Any]]


class PoriWorker:
    """Independent durable-queue worker with graceful shutdown and circuit breaker."""

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        handlers: dict[str, JobHandler] | None = None,
        worker_id: str | None = None,
        circuit_breaker: CircuitBreaker | None = None,
    ) -> None:
        self.session_factory = session_factory
        self.handlers = handlers or {}
        self.worker_id = worker_id or f"pori-worker-{uuid.uuid4().hex[:8]}"
        self.circuit_breaker = circuit_breaker or CircuitBreaker()
        self._stop_requested = False

    def request_shutdown(self) -> None:
        self._stop_requested = True

    def run_once(self) -> bool:
        """Claim and execute a single eligible job; return True if a job was processed."""
        if self._stop_requested:
            return False

        with self.session_factory() as db:
            job = claim_next_job(db, worker_id=self.worker_id)
            if job is None:
                return False
            job_id = job.id
            job_type = job.job_type
            payload = json.loads(job.payload_json)
            mark_job_running(db, job, worker_id=self.worker_id)
            db.commit()

        if not self.circuit_breaker.allow_request(job_type):
            with self.session_factory() as db:
                j = db.get(type(job), job_id)
                if j is not None:
                    fail_job(db, j, f"Circuit breaker open for {job_type}.")
                    db.commit()
            return True

        handler = self.handlers.get(job_type)
        if handler is None:
            with self.session_factory() as db:
                j = db.get(type(job), job_id)
                if j is not None:
                    fail_job(db, j, f"No handler for job_type={job_type}", non_retryable=True)
                    db.commit()
            return True

        try:
            with self.session_factory() as db:
                result = handler(db, payload)
                j = db.get(type(job), job_id)
                if j is not None:
                    complete_job(db, j, result)
                db.commit()
            self.circuit_breaker.record_success(job_type)
        except Exception as exc:
            self.circuit_breaker.record_failure(job_type)
            with self.session_factory() as db:
                j = db.get(type(job), job_id)
                if j is not None:
                    fail_job(db, j, f"{type(exc).__name__}: {exc}")
                    db.commit()
        return True

    def run_loop(self, poll_interval_sec: float = 2.0) -> None:
        """Run polling loop until SIGINT/SIGTERM."""
        while not self._stop_requested:
            processed = self.run_once()
            if not processed:
                time.sleep(poll_interval_sec)


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    engine = build_engine(settings)
    session_factory = build_session_factory(engine)
    worker = PoriWorker(session_factory=session_factory)

    def _handle_signal(_signum: int, _frame: Any) -> None:
        logger.info("PORI worker shutdown requested.")
        worker.request_shutdown()

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)
    logger.info("Starting independent PORI worker %s", worker.worker_id)
    worker.run_loop()


if __name__ == "__main__":
    main()
