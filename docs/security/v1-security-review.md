# OpenRift V1.0 — Final Pre-Staging Security Review

## Findings Summary

| Severity | Area | Finding & Mitigation | Status |
| --- | --- | --- | --- |
| Critical | All | None identified | Clear |
| High | All | None identified | Clear |
| Medium | Rate Limiting & MCP Approvals | `AuthRateLimiter` and `McpApprovalStore` are in-process; enforce `--workers 1` in staging/beta (`render.yaml`) | Mitigated for Staging |
| Medium | Audit Ledger Concurrency | Multi-process PostgreSQL deployments should serialize hash-chain appends via DB locking before scaling beyond 1 API worker | Documented |
| Low | CORS | No wildcard CORS configured; add explicit origin allowlist only if browser UI calls API directly | Safe Default |
| Informational | Live Postgres / External APIs | Live PostgreSQL, live Render/Vercel tokens, and external IDE host runs pending staging credentials | Tracked |

## Verified Security Controls

- `scrypt` (`N=2^14, r=8, p=1`) password hashing and SHA-256 opaque bearer sessions
- Local-first localhost binding + Host/Origin DNS-rebinding guards
- Server-side workspace RBAC and tenant isolation across REST, MCP, and PORI
- Hash-chained `AuditEvent` ledger with secret redaction
- SSRF validation on PORI monitoring targets and single-use L1/L2/L3 recovery approvals
