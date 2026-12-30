"""Says a hidden address in words in every JSON answer (#5560): "a home in Census block group 2, tract 125.02".

The routes answer as before: ``api.privacy_redaction`` takes each home address out and leaves "(address removed)", and the
code that looks for that mark still finds it. This middleware is the last step before an answer leaves the API or is
cached: it finds the decision each text belongs to, reads those decisions' areas in one query, and has
``core_lib.privacy.home_area`` write the words. An answer with no mark in it is passed on untouched.

It never sees an address. When the areas can't be read, a hidden address is "an address (not shown)".
"""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Awaitable, Callable, Mapping
from typing import Any

from core_lib.privacy.home_area import Home, address_in_words, load_homes
from core_lib.privacy.names import ADDRESS_MASK
from loguru import logger
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

#: What someone said, word for word. The bracket stays: it shows where we cut the quote, and our words aren't theirs.
QUOTE_FIELDS = frozenset(
    {
        "excerpt", "source_excerpt", "announced_source_excerpt", "quote", "quote_highlighted", "evidence", "evidence_passage",
        "matched_text", "match_text", "text", "stance_evidence", "company_evidence", "shape_cue_text",
    }
)  # fmt: skip

_MASK = ADDRESS_MASK.encode()
_ID = re.compile(r"[0-9a-f]{32}")
_LINK = re.compile(r"/decisions/([0-9a-f]{32})\b")
_LOOKUP_TIMEOUT_S = 0.5
#: Above this many bytes, the JSON is read and written in a thread, so other requests go on.
_THREAD_BYTES = 200_000

Lookup = Callable[[set[str]], Awaitable[Mapping[str, Home]]]


def _own_id(obj: dict[str, Any]) -> str | None:
    """The one decision this object is, or "" when it is another record, or None when it doesn't say."""
    if isinstance(v := obj.get("event_decision_id"), str) and v:
        return v if _ID.fullmatch(v) else ""
    links = {m[1] for v in obj.values() if isinstance(v, str) and (m := _LINK.search(v))}
    if links:
        return links.pop() if len(links) == 1 else ""
    for key in ("source_id", "id"):
        if (v := obj.get(key)) not in (None, ""):
            return v if isinstance(v, str) and _ID.fullmatch(v) else ""
    return None


def _walk(value: Any, key: str, decision: str, edit: Callable[[str, str], str]) -> Any:
    """``value`` with ``edit(text, decision id)`` run on each text that isn't a quote. An object without an id of its own
    belongs to the decision around it."""
    if isinstance(value, str):
        return edit(value, decision) if ADDRESS_MASK in value and key not in QUOTE_FIELDS else value
    if isinstance(value, list):
        return [_walk(v, key, decision, edit) for v in value]
    if isinstance(value, dict):
        own = _own_id(value)
        decision = decision if own is None else own
        return {k: _walk(v, k, decision, edit) for k, v in value.items()}
    return value


async def in_words(payload: Any, lookup: Lookup) -> Any:
    """``payload`` (parsed JSON) with each hidden address said in words."""
    ids: set[str] = set()

    def note(text: str, decision: str) -> str:
        ids.add(decision)
        return text

    _walk(payload, "", "", note)
    ids.discard("")
    homes: Mapping[str, Home] = await lookup(ids) if ids else {}
    return _walk(payload, "", "", lambda text, decision: address_in_words(text, homes.get(decision)))


async def read_homes(ids: set[str]) -> Mapping[str, Home]:
    """The homes of these decisions from the serving database, or none when it can't answer in time."""

    async def read() -> Mapping[str, Home]:
        from api.routes.search_postgres import get_db_pool

        async with (await get_db_pool()).acquire() as conn:
            return await load_homes(conn, ids)

    try:
        return await asyncio.wait_for(read(), _LOOKUP_TIMEOUT_S)
    except Exception as e:  # noqa: BLE001 - the address is already out; only the area's name is missing
        logger.warning("home areas not read ({}); hidden addresses are served without an area", type(e).__name__)
        return {}


class HomeWordsMiddleware:
    """Added first, so it runs inside the response cache: a cached answer already holds the words."""

    def __init__(self, app: ASGIApp, lookup: Lookup | None = None) -> None:
        self.app = app
        self.lookup = lookup

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith("/api/"):
            await self.app(scope, receive, send)
            return
        start: Message | None = None
        body = bytearray()

        async def words(message: Message) -> None:
            nonlocal start
            if message["type"] == "http.response.start":
                headers = MutableHeaders(raw=list(message["headers"]))
                if headers.get("content-type", "").startswith("application/json") and "content-encoding" not in headers:
                    start = message
                    return
            if start is None or message["type"] != "http.response.body":
                await send(message)
                return
            body.extend(message.get("body", b""))
            if message.get("more_body"):
                return
            said = await self._said(bytes(body)) if _MASK in body else bytes(body)
            if said != body:
                headers = MutableHeaders(raw=list(start["headers"]))
                headers["content-length"] = str(len(said))
                if "etag" in headers:
                    del headers["etag"]
                start = {**start, "headers": headers.raw}
            await send(start)
            await send({"type": "http.response.body", "body": said, "more_body": False})

        await self.app(scope, receive, words)

    async def _said(self, body: bytes) -> bytes:
        lookup = self.lookup or read_homes
        try:
            if len(body) < _THREAD_BYTES:
                return _dump(await in_words(json.loads(body), lookup))
            payload = await asyncio.to_thread(json.loads, body)
            return await asyncio.to_thread(_dump, await in_words(payload, lookup))
        except (ValueError, RecursionError) as e:
            logger.warning("hidden addresses not put in words ({})", type(e).__name__)
            return body


def _dump(payload: Any) -> bytes:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
