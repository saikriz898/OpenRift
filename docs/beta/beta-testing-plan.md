# OpenRift V1.0 — Controlled Private Beta Testing Plan

**Scope:** Controlled staging & invited private beta only. Public registration remains disabled until owner authorization.

## 1. Functional Beta Test Matrix

- **Identity & Workspaces:** User registration, login, session revocation, workspace creation, RBAC role enforcement, cross-tenant denial.
- **UPBI Workflows:** Project creation and assessment across all 4 modes (`new`, `existing`, `upgrade`, `recovery`), milestone cycle checks, digest-bound plan approval, and immutable baseline verification.
- **Intelligence & EGM:** 12-agent discovery, 5-gate evaluation, PIA analysis, Knowledge Graph queries, and EGM secret/chat-dump rejection.
- **MCP & SDKs:** STDIO and Streamable HTTP `/mcp/` tool discovery, single-use parameter-bound write approval, `openrift` (Python), and `@openrift/sdk` (TypeScript).
- **PORI Operations:** Target registration, incident lifecycle, diagnosis, L1/L2/L3 recovery approvals, DLQ replay, and worker restart recovery.

## 2. Non-Functional & Resilience Checks

- API latency, rate-limit `429` responses, and correlation ID tracing
- `pori_worker.py` crash/restart lease recovery and PostgreSQL `FOR UPDATE SKIP LOCKED` claiming
- Responsive layout and keyboard navigation across `website/` routes

## 3. Beta Governance

- Testers onboarded via isolated test workspaces only; zero production customer data.
- Issues triaged by severity (`Critical`, `High`, `Medium`, `Low`) with immediate escalation for auth, isolation, or PORI safety regressions.
