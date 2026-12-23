"""Polite read-only client for the public CommunityOne Navigator API.

The MCP server reads nothing else: no database, no credentials. The base URL comes from ``OPEN_NAVIGATOR_API_BASE``
(default the production site), so the same server can point at a local API during development.
"""

from __future__ import annotations

import os
import threading
import time
from collections.abc import Callable
from typing import Any

import httpx
from loguru import logger
from mcp.server.mcpserver.exceptions import ToolError as MCPToolError

from navigator_mcp import __version__

DEFAULT_API_BASE = "https://www.communityone.com"
SITE_BASE = "https://www.communityone.com"
USER_AGENT = f"open-navigator-mcp/{__version__} (+https://github.com/getcommunityone/open-navigator)"
MAX_RETRIES = 3


class APIError(MCPToolError):
    """The API answered with an error the tool should report instead of data."""


class NavigatorAPI:
    """GET JSON from the CommunityOne Navigator API with a minimum gap between requests and bounded retries."""

    def __init__(
        self,
        base_url: str | None = None,
        min_interval: float = 0.2,
        timeout: float = 30.0,
        http_factory: Callable[..., Any] = httpx.Client,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.base_url = (base_url or os.getenv("OPEN_NAVIGATOR_API_BASE") or DEFAULT_API_BASE).rstrip("/")
        self.min_interval = min_interval
        self._sleep = sleep
        self._last = 0.0
        self._lock = threading.Lock()
        self._http = http_factory(
            timeout=timeout,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json", "Accept-Encoding": "gzip"},
            follow_redirects=True,
        )

    def _throttle(self) -> None:
        with self._lock:
            wait = self.min_interval - (time.monotonic() - self._last)
            if wait > 0:
                self._sleep(wait)
            self._last = time.monotonic()

    def _get(self, path: str, params: dict[str, Any] | None, retry_5xx: bool = True) -> httpx.Response:
        clean = {k: v for k, v in (params or {}).items() if v is not None and v != ""}
        for attempt in range(MAX_RETRIES + 1):
            self._throttle()
            try:
                resp = self._http.get(f"{self.base_url}{path}", params=clean)
            except httpx.TransportError as err:
                if attempt == MAX_RETRIES:
                    raise APIError(f"CommunityOne Navigator API unreachable ({err.__class__.__name__})") from err
                self._sleep(2.0 ** attempt)
                continue
            if resp.status_code == 429 or (retry_5xx and resp.status_code >= 500):
                if attempt == MAX_RETRIES:
                    raise APIError(f"CommunityOne Navigator API error {resp.status_code} on {path}")
                retry_after = resp.headers.get("Retry-After")
                wait = float(retry_after) if retry_after and retry_after.isdigit() else 2.0 ** attempt
                logger.warning("API {} on {}; retrying in {:.0f}s", resp.status_code, path, wait)
                self._sleep(min(wait, 60.0))
                continue
            return resp
        raise APIError("unreachable")

    def get_json(self, path: str, params: dict[str, Any] | None = None) -> Any:
        """Decoded JSON, or None for a 404. Other 4xx raise APIError."""
        resp = self._get(path, params)
        if resp.status_code == 404:
            return None
        if resp.status_code >= 400:
            raise APIError(f"CommunityOne Navigator API error {resp.status_code} on {path}")
        return resp.json()

    def post_event(self, path: str, body: dict[str, Any]) -> bool:
        """POST a small JSON body and report whether the API stored it (2xx). Never raises and never retries: the
        caller sends and forgets (#2297), so a failure must not block the reader. Only the body is sent."""
        self._throttle()
        try:
            resp = self._http.post(f"{self.base_url}{path}", json=body)
        except httpx.TransportError as err:
            logger.warning("POST {} failed ({})", path, err.__class__.__name__)
            return False
        return 200 <= resp.status_code < 300

    def get_bytes(self, path: str, params: dict[str, Any] | None = None, max_bytes: int = 40_000_000) -> bytes:
        """Raw body (for PDFs through the document proxy), capped at ``max_bytes``."""
        # The document proxy answers 502 when the government's own site fails: retrying here won't help, so this
        # is one streamed request, read only up to max_bytes.
        self._throttle()
        url = f"{self.base_url}{path}"
        with self._http.stream("GET", url, params={k: v for k, v in (params or {}).items() if v is not None}) as resp:
            if resp.status_code >= 400:
                raise APIError(f"CommunityOne Navigator API error {resp.status_code} on {path}")
            declared = resp.headers.get("content-length")
            if declared and declared.isdigit() and int(declared) > max_bytes:
                raise APIError("document is larger than this server reads")
            chunks: list[bytes] = []
            size = 0
            for chunk in resp.iter_bytes():
                size += len(chunk)
                if size > max_bytes:
                    raise APIError("document is larger than this server reads")
                chunks.append(chunk)
        return b"".join(chunks)

    def close(self) -> None:
        close = getattr(self._http, "close", None)
        if close:
            close()
