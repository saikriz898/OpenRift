# Kiro — OpenRift Integration Guide

**Verification Date:** `2026-12-16`  
**Supported Transports:** Local `stdio`, Remote `Streamable HTTP`

## Configuration (`Kiro: Open user MCP config (JSON)`)

```json
{
  "mcpServers": {
    "openrift-local": {
      "command": "python",
      "args": ["-m", "app.mcp_server.stdio"],
      "disabled": false
    },
    "openrift-remote": {
      "url": "https://api.openrift.example.com/mcp/",
      "headers": {
        "Authorization": "Bearer <OPENRIFT_TOKEN>"
      }
    }
  }
}
```

## Authentication & Limitations

- Do not add write tools (`openrift_create_project`, `openrift_run_engineering_analysis`) to `autoApprove`; OpenRift enforces single-use bound `approval_token`s server-side regardless of client settings.
