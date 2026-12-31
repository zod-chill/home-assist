"""Home Assist MCP server.

A standalone microservice that exposes household data — notifications,
calendar events, people, recipes, shopping list, and topic summaries — to
any MCP client over the streamable-HTTP transport, so the server can be
reached from anywhere on the home network rather than only from the
machine it runs on.

The service layer it wraps lives in ``backend/app``; this package is a thin
transport shell plus its own database session factory.
"""

from home_assist_mcp.server import create_server

__all__ = ["create_server"]
