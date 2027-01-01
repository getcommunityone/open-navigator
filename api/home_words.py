"""Says a hidden address in words in every JSON answer (#5560): "a home in northeast Springfield near Main St".

The routes answer as before: ``api.privacy_redaction`` takes each home address out and leaves "(address removed)", and the
code that looks for that mark still finds it. This middleware is the last step before an answer leaves the API or is
cached: it finds the decision each text belongs to, reads those decisions' areas in one query, and has
``core_lib.privacy.home_area`` write the words.

Where an answer gives the area of a home, in words, as a place's label or as an approximate point, the private people named
with it become "a person" (``[name]`` in a quote): together the two would say where that person lives (owner's rule).

An answer with no mark and no area in it is passed on untouched. It never sees an address. When the areas can't be read, a
hidden address is "an address (not shown)", and that answer isn't cached.
"""

from __future__ import annotations

import asyncio
import json
import re
import time
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Mapping
from typing import Any

from core_lib.privacy.home_area import (
    Home,
    address_in_words,
    load_homes,
    names_cut,
    without_names,
)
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

#: What makes an answer worth reading: a hidden address, a point that stands for a home's area, or that area as a label.
_MARKS = re.compile(
    re.escape(ADDRESS_MASK).encode() + rb'|"location_is_approximate":\s?true|"place_label":\s?"(?:A home|An address) in '
)
_AREA_LABELS = ("A home in ", "An address in ")
_ID = re.compile(r"[0-9a-f]{32}")
_LINK = re.compile(r"/decisions/([0-9a-f]{32})\b")
_LOOKUP_TIMEOUT_S = 1.5
#: Above this many bytes, the JSON is read and written in a thread, so other requests go on.
_THREAD_BYTES = 200_000
#: Bounded LRU cache of public Census area labels keyed by event_decision_id (#5947).
#: Never stores addresses or user data; cleared on publish via clear_inner_caches(). Each entry holds when it was read and
#: runs out after five minutes, so a rebuild that doesn't move the data version is seen too.
_HOME_CACHE_MAX = 4096
_HOME_CACHE_TTL_S = 300.0
_HOME_CACHE: OrderedDict[str, tuple[float, Home | None]] = OrderedDict()


def clear_home_cache() -> int:
    """Drop cached decision home area labels (tests, and after a publish)."""
    global _HOME_CACHE
    n = len(_HOME_CACHE)
    _HOME_CACHE = OrderedDict()  # a new one: a read that began before this writes to the old one
    return n

#: The homes of these decisions, or None when they can't be read now.
Lookup = Callable[[set[str]], Awaitable[Mapping[str, Home] | None]]
#: The text, its field, its decision's id ("" for none), and whether it stands with the area of a home.
Edit = Callable[[str, str, str, bool], str]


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


def _gives_an_area(obj: dict[str, Any]) -> bool:
    place = obj.get("place")
    return (
        obj.get("location_is_approximate") is True
        or (isinstance(place, dict) and place.get("location_is_approximate") is True)
        or (isinstance(label := obj.get("place_label"), str) and label.startswith(_AREA_LABELS))
    )


def _walk(value: Any, key: str, decision: str, with_area: bool, edit: Edit) -> Any:
    """``value`` with ``edit`` run on each text. An object without an id of its own belongs to the decision around it."""
    if isinstance(value, str):
        return edit(value, key, decision, with_area)
    if isinstance(value, list):
        return [_walk(v, key, decision, with_area, edit) for v in value]
    if isinstance(value, dict):
        own = _own_id(value)
        if own is not None and own != decision:
            decision, with_area = own, False
        with_area = with_area or _gives_an_area(value)
        return {k: _walk(v, k, decision, with_area, edit) for k, v in value.items()}
    return value


def _hidden(text: str, key: str) -> bool:
    return ADDRESS_MASK in text and key not in QUOTE_FIELDS


async def in_words(payload: Any, lookup: Lookup) -> tuple[Any, bool]:
    """``payload`` (parsed JSON) with each hidden address said in words, and whether the areas could be read."""
    ids: set[str] = set()

    def note(text: str, key: str, decision: str, _with_area: bool) -> str:
        if _hidden(text, key):
            ids.add(decision)
        return text

    _walk(payload, "", "", False, note)
    ids.discard("")
    read = await lookup(ids) if ids else {}
    homes = read or {}

    def say(text: str, key: str, decision: str, with_area: bool) -> str:
        home = homes.get(decision)
        with_area = with_area or bool(home and home.area)
        if key in QUOTE_FIELDS:
            return names_cut(text) if with_area else text
        if with_area and (said := without_names(text)) != text:
            text = "A speaker" if said == "A person" else said  # a field that holds only the name
        return address_in_words(text, home)

    return _walk(payload, "", "", False, say), read is not None


async def read_homes(ids: set[str]) -> Mapping[str, Home] | None:
    """The homes of these decisions from the serving database (cached by decision id), or None on timeout."""
    if not ids:
        return {}
    result: dict[str, Home] = {}
    missing: set[str] = set()
    cache, now = _HOME_CACHE, time.monotonic()
    for dec_id in ids:
        held = cache.get(dec_id)
        if held is None or now - held[0] > _HOME_CACHE_TTL_S:
            missing.add(dec_id)
            continue
        cache.move_to_end(dec_id)
        if held[1] is not None:
            result[dec_id] = held[1]
    if not missing:
        return result

    async def read() -> Mapping[str, Home]:
        from api.routes.search_postgres import get_db_pool

        async with (await get_db_pool()).acquire() as conn:
            return await load_homes(conn, missing)

    try:
        fetched = await asyncio.wait_for(read(), _LOOKUP_TIMEOUT_S)
    except Exception as e:  # noqa: BLE001 - the address is already out; only the area's name is missing
        logger.warning("home areas not read ({}); hidden addresses are served without an area", type(e).__name__)
        return None
    for dec_id in missing:
        home = fetched.get(dec_id)
        cache[dec_id] = (now, home)
        cache.move_to_end(dec_id)
        if home is not None:
            result[dec_id] = home
    while len(cache) > _HOME_CACHE_MAX:
        cache.popitem(last=False)
    return result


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
            said, areas_read = await self._said(bytes(body)) if _MARKS.search(body) else (bytes(body), True)
            if said != body or not areas_read:
                headers = MutableHeaders(raw=list(start["headers"]))
                headers["content-length"] = str(len(said))
                if "etag" in headers:
                    del headers["etag"]
                if not areas_read:  # the next reader gets the area
                    headers["cache-control"] = "no-store"
                start = {**start, "headers": headers.raw}
            await send(start)
            await send({"type": "http.response.body", "body": said, "more_body": False})

        await self.app(scope, receive, words)

    async def _said(self, body: bytes) -> tuple[bytes, bool]:
        lookup = self.lookup or read_homes
        try:
            if len(body) < _THREAD_BYTES:
                payload, areas_read = await in_words(json.loads(body), lookup)
                return _dump(payload), areas_read
            payload, areas_read = await in_words(await asyncio.to_thread(json.loads, body), lookup)
            return await asyncio.to_thread(_dump, payload), areas_read
        except (ValueError, RecursionError) as e:
            logger.warning("hidden addresses not put in words ({})", type(e).__name__)
            return body, True


def _dump(payload: Any) -> bytes:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
