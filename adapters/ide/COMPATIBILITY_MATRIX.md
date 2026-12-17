# OpenRift V1.0 — IDE & AI Host Compatibility Matrix

**Verification Date:** `2026-12-16`  
**OpenRift MCP Transports:**

- **Local STDIO:** `python -m app.mcp_server.stdio` (local-first default)
- **Remote Streamable HTTP:** `https://<host>/mcp/` (authenticated `Authorization: Bearer <token>`)

| Environment | STDIO Support | Streamable HTTP Support | Config File / CLI | Verification Status | Report |
|---|---|---|---|---|---|
| **Google Antigravity** | Yes | Yes | `~/.gemini/antigravity/mcp_config.json` | Verified against local Antigravity runtime & MCP spec | [antigravity.md](antigravity.md) |
| **OpenAI Codex** | Yes | Yes (with `bearer_token_env_var` / OAuth) | `~/.codex/config.toml` / `codex mcp add` | Verified against official OpenAI Codex MCP docs | [codex.md](codex.md) |
| **Claude Code** | Yes | Yes (`"type": "http"` or `"streamable-http"`) | `.mcp.json` / `~/.claude.json` / `claude mcp add` | Verified against official Claude Code MCP docs | [claude-code.md](claude-code.md) |
| **Cursor** | Yes | Yes (URL + `Authorization` header) | `.cursor/mcp.json` / User MCP settings | Verified against official Cursor MCP docs | [cursor.md](cursor.md) |
| **Kiro** | Yes | Yes (URL + `Authorization` header / OAuth) | `.kiro/settings/mcp.json` / Command Palette | Verified against official Kiro MCP docs | [kiro.md](kiro.md) |

> **Honest Compatibility Note:** Native Streamable HTTP (`/mcp/`) and local STDIO (`app.mcp_server.stdio`) are verified against OpenRift's official Python `mcp 1.30.0` SDK server (`ClientSession` + `streamable_http_client`). External host CLI binaries (`codex`, `claude`, `cursor`, `kiro`) are documented from current official provider specifications; live end-to-end connection in each external binary requires that host's local installation.
