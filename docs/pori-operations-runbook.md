# OpenRift V1.0 — PORI Operations & Worker Runbook

This runbook covers running and operating the **PORI (Production Operations & Recovery Intelligence)** worker and control plane.

## Independent Worker Deployment

Run the PORI worker as a separate process (e.g., Render Background Worker) from monitored customer applications:

```bash
python workers/pori_worker.py
```

### Required Environment Variables (Hosted)

- `OPENRIFT_ENVIRONMENT=production`
- `OPENRIFT_AUTH_MODE=hosted`
- `OPENRIFT_DATABASE_MODE=postgresql`
- `OPENRIFT_DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:5432/openrift`

### Local-First Mode Note

In `local_first` SQLite mode, run a single worker instance (`pori_worker.py`); hosted multi-worker deployments use PostgreSQL `FOR UPDATE SKIP LOCKED`.

## L1 / L2 / L3 Recovery Policies

- **L1 (Safe Automatic):** Restricted to allow-listed low-risk operations (`diagnostics.snapshot`, `cache.refresh`).
- **L2 (Approval-Gated):** Requires workspace write permission and a single-use, digest-bound approval token.
- **L3 (Critical Owner-Only):** Requires explicit `Role.OWNER` approval token (e.g., `rollback_deploy`).

## Dead-Letter Queue (DLQ) Replay

Failed jobs exceeding `max_attempts` transition to `DEAD_LETTER`. Inspect `last_error` and replay via `POST /api/v1/workspaces/{workspace_id}/pori/jobs/{job_id}/replay`.
