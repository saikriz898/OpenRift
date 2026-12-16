# OpenRift V1.0 — PostgreSQL Live Verification Procedure

**Status:** Outstanding (PostgreSQL server / Docker daemon unavailable in current local environment; offline PostgreSQL DDL generation verified via Alembic).

## Prerequisites

- PostgreSQL 15+ (local Docker container or staging managed Postgres)
- `OPENRIFT_DATABASE_URL` formatted with `postgresql+psycopg://`

## 1. Start Ephemeral Local PostgreSQL (Optional Local Test)

```bash
docker run --rm --name openrift-pg-verify \
  -e POSTGRES_USER=openrift \
  -e POSTGRES_PASSWORD=openrift_verify_only \
  -e POSTGRES_DB=openrift \
  -p 5432:5432 \
  -d postgres:16-alpine
```

## 2. Run Alembic Migrations & Verify Ordering

```bash
cd backend
export OPENRIFT_ENVIRONMENT=staging
export OPENRIFT_AUTH_MODE=hosted
export OPENRIFT_DATABASE_MODE=postgresql
export OPENRIFT_DATABASE_URL="postgresql+psycopg://openrift:openrift_verify_only@127.0.0.1:5432/openrift"

alembic upgrade head
alembic current
```

## 3. Run Full Backend Suite Against PostgreSQL

```bash
pytest -v
```

Verify specifically:

- Foreign-key constraints, indexes, and transaction isolation
- `AuthSession` and `AuditEvent` hash-chain persistence
- UPBI plan approval and immutable baseline enforcement
- `PoriJob` concurrent claiming (`FOR UPDATE SKIP LOCKED`), lease expiration, and DLQ replay
- EGM and workspace tenant isolation
