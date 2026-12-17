# OpenRift V1.0 — Render Staging Deployment Guide

This guide covers deploying the **FastAPI Backend**, **PORI Worker**, and **PostgreSQL Database** on Render using `render.yaml`.

## Services Defined in `render.yaml`

1. `openrift-api-staging` (Web Service, `rootDir: backend`, `workers: 1`, health check `/readyz`, `preDeployCommand: alembic upgrade head`)
2. `openrift-pori-worker-staging` (Background Worker, `python workers/pori_worker.py`)
3. `openrift-postgres-staging` (Managed PostgreSQL)

## Required Environment Variables

- `OPENRIFT_ENVIRONMENT=staging`
- `OPENRIFT_AUTH_MODE=hosted`
- `OPENRIFT_DATABASE_MODE=postgresql`
- `OPENRIFT_DATABASE_URL` (injected from Render PostgreSQL `connectionString`)
- `OPENRIFT_LOG_LEVEL=INFO`

## Verification & Rollback

- Verify `/healthz` and `/readyz` return `200 OK` after deploy.
- Keep `--workers 1` for staging/private beta because `AuthRateLimiter` and `McpApprovalStore` are in-process.
- On migration or runtime failure, roll back the Render service to the previous deploy and restore from the pre-migration PostgreSQL snapshot if schema changes occurred.
