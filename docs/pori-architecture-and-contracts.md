# OpenRift V1.0 — PORI Architecture & Contracts (Phase 9A)

**Status:** Phase 9A Design Baseline  
**Date:** 2026-12-16  
**Scope:** Production Operations & Recovery Intelligence (PORI) architecture, domain model, state machines, API/worker contracts, threat model, and ADRs.

---

## 1. Subsystem Boundaries & Deployment Independence

PORI is an **independently deployable worker runtime** (`workers/`) paired with a **PORI Control Plane** (`backend/app/pori/`) sharing relational persistence (PostgreSQL in hosted mode, SQLite in local-first mode):

- **OpenRift API (`backend/app/api/pori.py`):** Workspace-scoped REST endpoints for targets, incidents, diagnoses, recovery proposals, bound L2/L3 approvals, and verification reports.
- **PORI Control Plane (`backend/app/pori/`):** State-machine enforcement, deduplication/correlation, evidence-backed diagnosis, L1/L2/L3 policy evaluation, and single-use digest-bound approval validation.
- **PORI Durable Queue & Worker (`workers/pori_worker.py`):** Independent process polling `pori_jobs` with lease-based claiming, heartbeat, bounded exponential backoff + jitter, circuit breakers, and dead-letter queue (DLQ). **A monitored customer application crash cannot disable the PORI worker.**
- **Provider Adapters (`backend/app/adapters/`):** Render and Vercel adapters with explicit capability matrices, SSRF-validated health probes, and reconciliation before retrying uncertain writes.
- **Audit Ledger (`AuditEvent`):** Every incident transition, approval, recovery execution, and verification outcome is recorded in the hash-chained ledger.

---

## 2. Domain Model (Relational Entities)

1. `pori_jobs`: Durable queue jobs (`id`, `workspace_id`, `job_type`, `idempotency_key`, `status`, `payload_json`, `attempts`, `max_attempts`, `lease_owner`, `lease_expires_at`, `next_run_at`, `last_error`, `result_json`, `created_at`, `updated_at`).
2. `monitor_targets`: Registered health/deployment targets (`id`, `workspace_id`, `provider`, `target_url`, `service_ref`, `failure_threshold`, `cooldown_seconds`, `consecutive_failures`, `enabled`).
3. `incidents`: Incident lifecycle records (`id`, `workspace_id`, `target_id`, `dedup_key`, `title`, `severity`, `status`, `correlation_id`, `created_at`, `resolved_at`).
4. `incident_events`: Immutable append-only state-transition history for each incident.
5. `incident_evidence`: Provenance-tracked diagnostic evidence (health probe results, provider deploy/log snapshots).
6. `incident_diagnoses`: Epistemic diagnosis separating `facts`, `assumptions`, `unknowns`, `root_causes`, `confidence`, and `verification_criteria`.
7. `recovery_proposals`: Linked to `incident_id` + `diagnosis_id`, specifying `action_level` (`L1`, `L2`, `L3`), `provider`, `operation`, `params_json`, `proposal_digest`, `status`, `approval_token_hash`, `approved_by`, `approved_at`, `expires_at`, `execution_result_json`, `verification_status`.

---

## 3. Explicit State Machines

### Incident Lifecycle

`DETECTED -> TRIAGING -> INVESTIGATING -> DIAGNOSED -> RECOVERY_PROPOSED -> AWAITING_APPROVAL -> APPROVED -> EXECUTING -> VERIFYING -> (RESOLVED | FAILED | ESCALATED)`

- Terminal states: `RESOLVED`, `ESCALATED` (and `FAILED` may transition to `ESCALATED` or `RECOVERY_PROPOSED` for a new proposal).
- Invalid transitions are rejected with `409 Conflict` and audited.

### Durable Job Lifecycle

`QUEUED -> CLAIMED -> RUNNING -> COMPLETED`  
On retryable failure: `RUNNING -> RETRY_WAIT -> QUEUED` (bounded by `max_attempts`, exponential backoff + jitter).  
On exhausted retries or non-retryable error: `RUNNING -> DEAD_LETTER` (supports controlled replay).

### Recovery Outcome Separation

1. `ACTION_ACCEPTED` (provider accepted request)
2. `ACTION_COMPLETED` (provider reports completion)
3. `SERVICE_RECOVERED` (health probe passes)
4. `RECOVERY_VERIFIED` (post-stability verification run passes -> incident `RESOLVED`)

---

## 4. Security & Threat Model

- **L1 (Low-Risk Safe Automated):** Explicitly allow-listed, bounded, non-destructive diagnostics/cache-refresh only; never arbitrary commands.
- **L2 (Approval-Gated):** Service restart, config/deployment changes. Requires single-use approval bound to `(principal_id, workspace_id, incident_id, operation, params, proposal_digest)` with TTL and permission revalidation at execution time.
- **L3 (Critical Owner-Only):** Production rollback or destructive recovery. Requires `Role.OWNER` (`Permission.WORKSPACE_ADMIN`) explicit bound approval; **never** auto-approved by an agent or viewer/editor.
- **SSRF Protection:** Health-check URLs reject loopback/link-local/private metadata IPs (`169.254.169.254`, `127.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`) unless explicitly allowed in test/local config.
- **Non-Idempotent Business Operations:** Never blindly retry payments, bookings, or purchases; reconcile provider state before any retry.

---

## 5. Architecture Decision Records (ADRs)

- **ADR-9A-01 (Database-Backed Durable Queue without Redis):** Use `pori_jobs` in PostgreSQL (`FOR UPDATE SKIP LOCKED` in hosted mode) and SQLite (single-worker / serialized transactions in local-first mode). Avoids adding Redis operational overhead in V1.0 while remaining upgradeable.
- **ADR-9A-02 (Independent Worker Process):** `workers/pori_worker.py` runs outside the monitored customer application process and can be deployed as a separate Render Background Worker.
