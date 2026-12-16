# OpenRift V1.0 — Known Limitations

1. **Live PostgreSQL Execution Pending:** Migrations and queries are verified on SQLite and via PostgreSQL offline DDL generation; live PostgreSQL instance execution must be run against staging Postgres before private beta sign-off.
2. **Single-Worker API Rate Limiter & MCP Approval Store:** `AuthRateLimiter` and `McpApprovalStore` currently use in-process memory. Staging/beta must run with `--workers 1` until multi-worker shared storage is added.
3. **Mocked Cloud Provider Transports:** `RenderAdapter` and `VercelAdapter` are verified with deterministic mock transports; live external diagnostics require owner-supplied tokens.
4. **External IDE Host Verification:** Google Antigravity MCP contract is tested locally; OpenAI Codex, Claude Code, Cursor, and Kiro guides are documented and await live verification inside those external hosts.
5. **PDF User Manual:** Intentionally not included in V1.0 release scope; online documentation is the primary user documentation experience.
