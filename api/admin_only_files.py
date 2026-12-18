"""Data files that only admins may read are never served as static files (#4146).

The website quality snapshot used to sit in ``web_app/public/data``, so anyone could download it. It is now written
outside that folder and served by ``GET /api/jurisdiction-mapping/quality-snapshot`` to admins. An older copy can still be
on disk (in ``web_app/public/data``, or in ``api/static/data`` from a past build), and three routes lead there: ``/data``,
``/static/data`` and the page fallback. This middleware answers 404 for the file name on every path.
"""

from __future__ import annotations

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

#: The same name is refused by the Vite dev server (``web_app/adminOnlyData.ts``), nginx and the deploy scripts.
ADMIN_ONLY_FILES = frozenset({"jurisdiction_mapping_quality.json"})


def is_admin_only_file(path: str) -> bool:
    """True when any part of ``path`` is an admin-only file, so a trailing ``/`` or ``/.`` doesn't get past."""
    return any(part.lower() in ADMIN_ONLY_FILES for part in path.replace("\\", "/").split("/"))


class AdminOnlyFilesMiddleware:
    """Answers 404 for an admin-only data file before any static mount sees the request."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and is_admin_only_file(scope["path"]):
            response = JSONResponse({"detail": "Not Found"}, status_code=404, headers={"Cache-Control": "no-store"})
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)
