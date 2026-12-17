"""The MCP server as an ASGI app for Streamable HTTP, with per-IP rate limits and an IP blocklist.

The limits come from core_lib.http.ratelimit (the same code the CommunityOne Navigator API uses), configured with MCP_*
environment variables: MCP_RATE_LIMIT_DEFAULT, MCP_IP_BLOCKLIST, MCP_IP_BLOCKLIST_FILE, MCP_TRUSTED_PROXIES and
the rest (web_docs/docs/development/rate-limits.md). In the CommunityOne Navigator repo core-lib is installed; a copy of
this package installed on its own runs without them and logs a warning, so put it behind a gateway that limits.
"""

from __future__ import annotations

from typing import Any

from loguru import logger
from mcp.server.mcpserver import MCPServer

# One tool call is one HTTP request, and each may make several API calls. 60 a minute with bursts of 30 is
# plenty for an assistant working through a question, and keeps one client from crowding out the others.
DEFAULT_LIMIT = "60/minute burst 30"


def build_http_app(
    server: MCPServer, *, host: str = "127.0.0.1", path: str = "/mcp"
) -> Any:
    app = server.streamable_http_app(
        streamable_http_path=path, stateless_http=True, host=host
    )
    try:
        from core_lib.http.ratelimit import RateLimitConfig, RateLimitMiddleware
    except ImportError:
        logger.warning(
            "core_lib is not installed: the MCP HTTP server has no per-IP rate limits or blocklist. "
            "Run it behind a gateway that limits (nginx limit_req, Kong, APISIX), or install core-lib."
        )
        return app
    config = RateLimitConfig.from_env("MCP", default=DEFAULT_LIMIT)
    logger.info(
        "MCP rate limit: {} per {:.0f} s, burst {}; {} blocked networks",
        config.default.limit,
        config.default.period,
        config.default.burst,
        len(config.blocklist),
    )
    return RateLimitMiddleware(app, config, service="mcp")
