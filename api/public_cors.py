"""Open CORS for the free public API only (#3242).

The site's ``CORSMiddleware`` trusts only our own origins, with credentials. The public obituary API and its RSS feed
must be callable from any site's browser code, with no key and no cookies. ``PublicCORSMiddleware`` wraps the app
outside ``CORSMiddleware`` and, for a request whose path starts with one of ``prefixes`` (and only then):

* answers a CORS preflight itself (204, ``Access-Control-Allow-Origin: *``, GET/HEAD/OPTIONS), so the restrictive
  middleware never refuses it;
* drops the request's ``Origin`` header before passing it on, so the restrictive middleware adds nothing, and puts
  ``Access-Control-Allow-Origin: *`` on the answer. ``Access-Control-Allow-Credentials`` is never sent, so a browser
  never attaches cookies.

Every other path goes straight through unchanged and keeps the site's CORS.
"""

from __future__ import annotations

from collections.abc import Iterable

from starlette.types import ASGIApp, Message, Receive, Scope, Send

ALLOW_METHODS = "GET, HEAD, OPTIONS"
EXPOSE_HEADERS = "Retry-After, RateLimit-Limit, RateLimit-Remaining, RateLimit-Reset"


class PublicCORSMiddleware:
    def __init__(self, app: ASGIApp, prefixes: Iterable[str]) -> None:
        self.app = app
        self.prefixes = tuple(prefixes)

    def _public(self, path: str) -> bool:
        return any(
            path == p or path.startswith(p.rstrip("/") + "/") for p in self.prefixes
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not self._public(scope.get("path", "")):
            await self.app(scope, receive, send)
            return

        headers = [(k, v) for k, v in scope.get("headers", []) if k != b"origin"]
        has_origin = len(headers) != len(scope.get("headers", []))
        is_preflight = (
            scope.get("method") == "OPTIONS"
            and has_origin
            and any(k == b"access-control-request-method" for k, _ in headers)
        )
        if is_preflight:
            await send(
                {
                    "type": "http.response.start",
                    "status": 204,
                    "headers": [
                        (b"access-control-allow-origin", b"*"),
                        (b"access-control-allow-methods", ALLOW_METHODS.encode()),
                        (b"access-control-allow-headers", b"*"),
                        (b"access-control-max-age", b"86400"),
                        (b"content-length", b"0"),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": b""})
            return

        async def send_with_cors(message: Message) -> None:
            if message["type"] == "http.response.start":
                kept = [
                    (k, v)
                    for k, v in message.get("headers", [])
                    if not k.lower().startswith(b"access-control-")
                ]
                kept += [
                    (b"access-control-allow-origin", b"*"),
                    (b"access-control-expose-headers", EXPOSE_HEADERS.encode()),
                ]
                message = {**message, "headers": kept}
            await send(message)

        await self.app({**scope, "headers": headers}, receive, send_with_cors)
