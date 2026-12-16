# OpenAI Codex — OpenRift Integration Guide

**Verification Date:** `2026-12-16`  
**Supported Transports:** Local `stdio`, Remote `Streamable HTTP`

## Setup via CLI or `~/.codex/config.toml`

### Local STDIO

```bash
codex mcp add openrift-local -- python -m app.mcp_server.stdio
```

### Remote Streamable HTTP

```toml
# ~/.codex/config.toml
[mcp_servers.openrift-remote]
url = "https://api.openrift.example.com/mcp/"
bearer_token_env_var = "OPENRIFT_TOKEN"
enabled = true
```

## Authentication & Limitations

- Remote Streamable HTTP requires `OPENRIFT_TOKEN` exported in the shell environment.
- Inspect active tools inside Codex with `codex mcp list` or `/mcp`.
- Write tools remain gated by single-use bound `approval_token`s.
