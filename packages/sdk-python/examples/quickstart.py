"""Runnable quickstart example for the OpenRift Python SDK."""

from __future__ import annotations

import os

from openrift import OpenRiftClient


def main() -> None:
    base_url = os.environ.get("OPENRIFT_BASE_URL", "http://127.0.0.1:8000")
    token = os.environ.get("OPENRIFT_TOKEN")
    client = OpenRiftClient(base_url=base_url, token=token)
    try:
        health = client.healthz()
        print("Service:", health.service, health.status)
    finally:
        client.close()


if __name__ == "__main__":
    main()
