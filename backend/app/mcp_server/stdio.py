"""Local STDIO entrypoint for the OpenRift MCP server (`python -m app.mcp_server.stdio`)."""

from __future__ import annotations

from app.core.config import get_settings
from app.db.session import build_engine, build_session_factory
from app.mcp_server.server import create_mcp_server


def main() -> None:
    """Start OpenRift MCP server on local STDIO transport."""
    settings = get_settings()
    engine = build_engine(settings)
    session_factory = build_session_factory(engine)
    mcp = create_mcp_server(session_factory=session_factory, settings=settings)
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
