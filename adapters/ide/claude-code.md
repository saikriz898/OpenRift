# Claude Code — OpenRift Integration Guide

**Verification Date:** `2026-12-16`  
**Supported Transports:** Local `stdio`, Remote `http` (`streamable-http`)

## Setup via CLI or `.mcp.json`

```bash
claude mcp add --transport stdio openrift-local -- python -m app.mcp_server.stdio
```

For remote Streamable HTTP (`.mcp.json` requires `"type": "http"` or `"streamable-http"`):

```json
{
  "mcpServers": {
    "openrift-remote": {
      "type": "http",
      "url": "https://api.openrift.example.com/mcp/",
      "headers": {
        "Authorization": "Bearer ${OPENRIFT_TOKEN}"
      }
    }
  }
}
```

## Authentication & Limitations

- Omitting `"type": "http"` in JSON causes Claude Code to misinterpret `url` entries as `stdio`.
- Consequential write tools require `MCP_WRITE` + single-use bound `approval_token`.
