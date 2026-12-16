# OpenRift TypeScript SDK (`@openrift/sdk`)

Official typed TypeScript client for the OpenRift V1.0 REST API.

## Installation

```bash
npm install @openrift/sdk
```

## Quickstart

```ts
import { OpenRiftClient } from "@openrift/sdk";

const client = new OpenRiftClient({
  baseUrl: "http://127.0.0.1:8000",
  token: "or_tok_...",
});
const workspaces = await client.listWorkspaces();
const projects = await client.listProjects(workspaces[0].id, { limit: 20, offset: 0 });
```
