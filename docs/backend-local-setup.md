# OpenRift Backend — Local Development Setup

This guide covers running the Phase 3 **OpenRift Core Application Foundation** (`backend/`) locally.

## Prerequisites

- Python 3.12+
- Virtual environment (`venv`)

## Setup

```bash
cd backend
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

## Database Migrations

By default, OpenRift runs in **local-first** mode using SQLite (`sqlite:///./openrift_local.db`) and binds to `127.0.0.1:8000`.

```bash
alembic upgrade head
```

For hosted **PostgreSQL**, set:

```bash
export OPENRIFT_ENVIRONMENT=development
export OPENRIFT_DATABASE_MODE=postgresql
export OPENRIFT_DATABASE_URL="postgresql+psycopg://USER:PASSWORD@HOST:5432/openrift"
alembic upgrade head
```

## Run the Server

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Verify endpoints:

- Liveness: `GET http://127.0.0.1:8000/healthz`
- Readiness: `GET http://127.0.0.1:8000/readyz`

## Quality & Tests

```bash
ruff check app tests alembic
mypy app tests
pytest
```
