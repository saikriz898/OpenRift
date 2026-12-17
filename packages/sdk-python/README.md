# OpenRift Python SDK (`openrift`)

Official typed Python client for the OpenRift V1.0 REST API.

## Installation

```bash
pip install openrift
```

## Quickstart

```python
from openrift import OpenRiftClient

client = OpenRiftClient(base_url="http://127.0.0.1:8000", token="or_tok_...")
workspaces = client.list_workspaces()
projects = client.list_projects(workspaces[0].id, limit=20, offset=0)
```
