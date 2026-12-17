# OpenRift V1.0 — Release & Staging Checklist

- [x] Local backend lint (`ruff`), type check (`mypy`), and 34 `pytest` tests passed
- [x] `@openrift/sdk` build, tests, and `npm audit --audit-level=high` passed
- [x] `website/` TypeScript check, `next build` (15 static routes), and `npm audit --audit-level=high` passed
- [x] `render.yaml` staging Blueprint prepared (`openrift-api-staging`, `openrift-pori-worker-staging`, `openrift-postgres-staging`)
- [x] PDF User Manual explicitly excluded from V1.0 scope; online docs serve as primary documentation
- [ ] Live PostgreSQL migration and concurrency verification executed against a running PostgreSQL instance
- [ ] Live Render & Vercel read-only diagnostics verified with owner-supplied tokens
- [ ] External IDE CLI MCP discovery verified in live Codex, Claude Code, Cursor, and Kiro hosts
- [ ] Owner authorization granted for remote push, tagging, package publishing, or deployment
