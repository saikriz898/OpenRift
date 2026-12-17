# Google Antigravity — OpenRift Integration Guide

**Verification Date:** `2026-12-16`  
**Supported Transports:** Local `stdio`, Remote `Streamable HTTP`

## Configuration (`mcp_config.json`)

```json
{
  "mcpServers": {
    "openrift-local": {
      "command": "d:/Proejct/OpenRift/backend/.venv/Scripts/python.exe",
      "args": ["-m", "app.mcp_server.stdio"],
      "env": {
        "OPENRIFT_AUTH_MODE": "local_first",
        "OPENRIFT_DATABASE_MODE": "sqlite",
        "OPENRIFT_DATABASE_URL": "sqlite:///d:/Proejct/OpenRift/backend/openrift_local.db"
      }
    }
  }
}
```

## Authentication & Capabilities

- **Local STDIO:** Uses `local_first` trust boundary (no account registration required).
- **Remote Streamable HTTP:** Point to `https://<host>/mcp/` with `Authorization: Bearer <OPENRIFT_TOKEN>`.
- **Tools:** 6 read-only tools (`openrift_list_projects`, `openrift_get_plan`, `openrift_list_agents`, `openrift_list_skills`, `openrift_query_kg`, `openrift_list_memory`) + 2 approval-gated write tools (`openrift_create_project`, `openrift_run_engineering_analysis`).

## Limitations

- Write tools require a single-use, parameter-bound `approval_token` issued via `POST /api/v1/mcp/workspaces/{workspace_id}/approvals`.
