# Cursor — OpenRift Integration Guide

**Verification Date:** `2026-12-16`  
**Supported Transports:** Local `stdio`, Remote `Streamable HTTP`

## Configuration (`.cursor/mcp.json`)

```json
{
  "mcpServers": {
    "openrift-local": {
      "command": "python",
      "args": ["-m", "app.mcp_server.stdio"]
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

- Never commit `.cursor/mcp.json` containing a live `OPENRIFT_TOKEN` to Git.
- Write tools require single-use bound `approval_token`s.
