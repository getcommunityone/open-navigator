"""In-memory cache of public JSON answers for ASGI apps (#2383).

Standard library only, like `core_lib.http.ratelimit`. Put it innermost (inside the rate limiter, CORS and gzip), so
limits still apply to cached answers and CORS/compression are worked out per request.

Why: every visitor to the home page asks the API the same national questions, and each answer was read from Neon
again. Neon's Free plan suspends the database once its monthly network transfer is used up (#2371). A few minutes of
caching turns thousands of identical reads into a handful.

What is cached, and only this:
- a GET whose path starts with an allowlisted prefix or equals an allowlisted exact path (public data routes; never
  auth, addresses, geocode, chat, contact, batch jobs or admin, so a looked-up address is never stored), and matches no
  exclude regex (#3540: an exclude carves a route that must never be cached out of a prefix, such as live vote counts);
- with no `Authorization` header (a signed-in request always goes through);
- answered 200, `application/json`, with no `Set-Cookie`, and a body no larger than the per-entry cap.

The key is the path plus the query string with its parameters sorted. Concurrent misses on one key make a single
upstream call; the others wait for it and are served its answer. Memory is bounded by total bytes, least recently used
first out. Responses carry `X-Cache: HIT|MISS`; a cacheable answer without its own `Cache-Control` gets
`public, max-age=60, s-maxage=<ttl>` so a CDN can cache it too.

Configuration from environment variables with a prefix (API_ for the web API):

  {P}_RESPONSE_CACHE_ENABLED    true | false (default true)
  {P}_RESPONSE_CACHE_TTL_S      seconds an answer is kept (default 300)
  {P}_RESPONSE_CACHE_MAX_MB     total memory for stored bodies (default 128)
  {P}_RESPONSE_CACHE_PREFIXES   comma separated path prefixes (replaces the built-in list when set)
  {P}_RESPONSE_CACHE_EXACT      comma separated exact paths (replaces the built-in list when set)
  {P}_RESPONSE_CACHE_EXCLUDE    comma separated regexes, searched against the path (added to the built-in list, never
                                replacing it, so a safety exclude can't be dropped by accident; a bad regex turns the
                                cache off rather than cache more than intended)
  {P}_RESPONSE_CACHE_VERSIONED_TTL_S  seconds an answer is kept while a data version is known (default 21600)

Data version (#3532). The app may pass `version`, an async callable returning a value that changes when the data does
(for the web API, Postgres's write counters on the served tables). It is asked only on a miss, just before the request
goes to the database anyway, and at most once a minute per process (#3538): a HIT never asks it, so cached answers make
no database call and let a sleeping database (Lakebase) stay asleep. While it answers, an answer is kept for the longer
`versioned_ttl_s`, and the whole cache is dropped when a miss finds the value changed. A key that is only ever hit keeps
its answer until a miss on any key sees the change, or until `versioned_ttl_s` runs out. While the version fails or
answers None, the plain `ttl_s` applies. The `Cache-Control` sent to browsers and CDNs keeps the plain `ttl_s`, since
they can't see the version.
"""

from __future__ import annotations

import asyncio
import os
import re
import time
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Hashable, Iterable, MutableMapping
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qsl, urlencode

from loguru import logger

Scope = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[MutableMapping[str, Any]]]
Send = Callable[[MutableMapping[str, Any]], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]

# A single answer larger than this is never stored (it would crowd out hundreds of small ones).
MAX_ENTRY_BYTES = 4 * 1024 * 1024
_TRUE = {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class ResponseCacheConfig:
    prefixes: tuple[str, ...]
    ttl_s: float = 300.0
    max_bytes: int = 128 * 1024 * 1024
    enabled: bool = True
    max_entry_bytes: int = MAX_ENTRY_BYTES
    versioned_ttl_s: float = 21600.0
    version_check_s: float = 60.0
    # #3540: paths matched by equality (where a prefix would also catch a route that must never be cached, such as
    # /api/stats vs /api/stats/search), and regexes searched against the path that veto a prefix or exact match.
    exact: tuple[str, ...] = ()
    exclude: tuple[str, ...] = ()
    _exclude_re: tuple[re.Pattern[str], ...] = field(init=False, repr=False, compare=False, default=())

    def __post_init__(self) -> None:
        # Normalise lists to tuples (the dataclass is frozen and hashable) and compile the excludes once; a bad regex
        # raises re.error here rather than letting a route through that was meant to be excluded.
        object.__setattr__(self, "prefixes", tuple(self.prefixes))
        object.__setattr__(self, "exact", tuple(self.exact))
        object.__setattr__(self, "exclude", tuple(self.exclude))
        object.__setattr__(self, "_exclude_re", tuple(re.compile(x) for x in self.exclude))

    def matches(self, path: str) -> bool:
        """True when `path` is on the allowlist: a prefix or exact match, and no exclude regex found in it."""
        if not (path in self.exact or any(path.startswith(p) for p in self.prefixes)):
            return False
        return not any(r.search(path) for r in self._exclude_re)

    @classmethod
    def from_env(
        cls,
        prefix: str,
        *,
        prefixes: Iterable[str],
        exact: Iterable[str] = (),
        exclude: Iterable[str] = (),
        ttl_s: float = 300.0,
        max_mb: float = 128.0,
        versioned_ttl_s: float = 21600.0,
    ) -> ResponseCacheConfig:
        env = lambda name, dflt: os.getenv(f"{prefix}_RESPONSE_CACHE_{name}", dflt)
        enabled = str(env("ENABLED", "true")).strip().lower() in _TRUE
        try:
            ttl = float(env("TTL_S", str(ttl_s)))
        except ValueError:
            logger.warning(
                "response cache: bad {}_RESPONSE_CACHE_TTL_S; using {}", prefix, ttl_s
            )
            ttl = ttl_s
        try:
            mb = float(env("MAX_MB", str(max_mb)))
        except ValueError:
            logger.warning(
                "response cache: bad {}_RESPONSE_CACHE_MAX_MB; using {}", prefix, max_mb
            )
            mb = max_mb
        try:
            vttl = float(env("VERSIONED_TTL_S", str(versioned_ttl_s)))
        except ValueError:
            logger.warning(
                "response cache: bad {}_RESPONSE_CACHE_VERSIONED_TTL_S; using {}",
                prefix,
                versioned_ttl_s,
            )
            vttl = versioned_ttl_s
        split = lambda raw: tuple(p.strip() for p in raw.split(",") if p.strip())
        raw = os.getenv(f"{prefix}_RESPONSE_CACHE_PREFIXES")
        chosen = split(raw) if raw else tuple(prefixes)
        raw_exact = os.getenv(f"{prefix}_RESPONSE_CACHE_EXACT")
        chosen_exact = split(raw_exact) if raw_exact else tuple(exact)
        # Excludes from the environment add to the built-in ones: dropping a safety exclude must take a code change.
        chosen_exclude = tuple(exclude) + split(os.getenv(f"{prefix}_RESPONSE_CACHE_EXCLUDE") or "")
        good_exclude: list[str] = []
        for pattern in chosen_exclude:
            try:
                re.compile(pattern)
            except re.error as exc:
                logger.error(
                    "response cache: bad exclude regex {!r} ({}); cache turned off rather than store too much",
                    pattern,
                    exc,
                )
                enabled = False
            else:
                good_exclude.append(pattern)
        return cls(
            prefixes=chosen,
            ttl_s=max(0.0, ttl),
            max_bytes=max(0, int(mb * 1024 * 1024)),
            enabled=enabled and ttl > 0,
            versioned_ttl_s=max(0.0, vttl),
            exact=chosen_exact,
            exclude=tuple(good_exclude),
        )


@dataclass
class _Entry:
    status: int
    headers: list[tuple[bytes, bytes]]
    body: bytes
    expires: float


def cache_key(scope: Scope) -> str:
    """Path plus the query string with its parameters sorted, so `?a=1&b=2` and `?b=2&a=1` share an entry."""
    qs = scope.get("query_string", b"").decode("latin-1")
    pairs = sorted(parse_qsl(qs, keep_blank_values=True))
    return (
        f"{scope.get('path', '')}?{urlencode(pairs)}"
        if pairs
        else str(scope.get("path", ""))
    )


class ResponseCache:
    """A byte-bounded LRU of answers with an expiry each. Not thread safe; one event loop per process."""

    def __init__(
        self, max_bytes: int, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.max_bytes = max_bytes
        self.clock = clock
        self._data: OrderedDict[str, _Entry] = OrderedDict()
        self._bytes = 0

    def __len__(self) -> int:
        return len(self._data)

    @property
    def bytes(self) -> int:
        return self._bytes

    def get(self, key: str) -> _Entry | None:
        e = self._data.get(key)
        if e is None:
            return None
        if e.expires <= self.clock():
            self._drop(key)
            return None
        self._data.move_to_end(key)
        return e

    def put(self, key: str, entry: _Entry) -> None:
        size = len(entry.body)
        if size > self.max_bytes:
            return
        if key in self._data:
            self._drop(key)
        self._data[key] = entry
        self._bytes += size
        while self._bytes > self.max_bytes and self._data:
            self._drop(next(iter(self._data)))

    def clear(self) -> int:
        """Drop every answer; returns how many there were."""
        n = len(self._data)
        self._data.clear()
        self._bytes = 0
        return n

    def _drop(self, key: str) -> None:
        e = self._data.pop(key, None)
        if e is not None:
            self._bytes -= len(e.body)


def _header(headers: Iterable[tuple[bytes, bytes]], name: bytes) -> bytes | None:
    for k, v in headers:
        if k.lower() == name:
            return v
    return None


class ResponseCacheMiddleware:
    """Serve stored copies of public JSON answers; see the module docstring for exactly what is cached."""

    def __init__(
        self,
        app: ASGIApp,
        config: ResponseCacheConfig,
        clock: Callable[[], float] = time.monotonic,
        version: Callable[[], Awaitable[Hashable | None]] | None = None,
    ) -> None:
        self.app = app
        self.config = config
        self.cache = ResponseCache(config.max_bytes, clock)
        self.clock = clock
        self.version = version
        self._inflight: dict[str, asyncio.Future[_Entry | None]] = {}
        self._version: Hashable | None = None
        self._version_known = False
        self._version_checked: float | None = None

    async def _check_version(self) -> None:
        """#3532: ask the data version at most once per `version_check_s`; drop every answer when it changed.

        Called only on a miss (#3538), never before replaying a HIT.
        """
        if self.version is None:
            return
        now = self.clock()
        if (
            self._version_checked is not None
            and now - self._version_checked < self.config.version_check_s
        ):
            return
        self._version_checked = (
            now  # set before the await, so concurrent requests ask only once
        )
        try:
            v = await self.version()
        except Exception as exc:  # noqa: BLE001 - a failed check must never fail a request
            logger.warning(
                "response cache: data version unavailable ({}); keeping answers {}s",
                exc,
                self.config.ttl_s,
            )
            v = None
        if v is None:
            # Entries already stored keep their expiry: on a failing database a stale answer beats a stampede.
            self._version_known = False
            return
        if self._version_known and v != self._version:
            logger.info(
                "response cache: data changed; dropped {} answers", self.cache.clear()
            )
        self._version, self._version_known = v, True

    def _ttl(self) -> float:
        return self.config.versioned_ttl_s if self._version_known else self.config.ttl_s

    def _cacheable_request(self, scope: Scope) -> bool:
        if (
            not self.config.enabled
            or scope.get("type") != "http"
            or scope.get("method") != "GET"
        ):
            return False
        if not self.config.matches(scope.get("path", "")):
            return False
        return _header(scope.get("headers") or [], b"authorization") is None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if not self._cacheable_request(scope):
            await self.app(scope, receive, send)
            return
        key = cache_key(scope)
        # #3538: a HIT never asks the data version, so cached answers make no database call and a sleeping database
        # (Lakebase bills per awake hour) stays asleep. The version is checked only on a miss, below.
        hit = self.cache.get(key)
        if hit is not None:
            await self._replay(hit, send, b"HIT")
            return
        waiting = self._inflight.get(key)
        if waiting is not None:
            # Another request is already fetching this answer: wait for it rather than asking the database again.
            entry = await asyncio.shield(waiting)
            if entry is not None:
                await self._replay(entry, send, b"HIT")
                return
            await self.app(scope, receive, send)
            return
        fut: asyncio.Future[_Entry | None] = asyncio.get_running_loop().create_future()
        self._inflight[key] = (
            fut  # registered before the version check, so concurrent misses on this key wait for it
        )
        try:
            # A miss reads the database anyway: ask the version now (at most once per `version_check_s`), so a change
            # drops the stale answers before this one is stored.
            await self._check_version()
            entry = await self._fetch(scope, receive, send)
            if entry is not None:
                self.cache.put(key, entry)
            fut.set_result(entry)
        except BaseException:
            if not fut.done():
                fut.set_result(None)
            raise
        finally:
            self._inflight.pop(key, None)

    async def _fetch(self, scope: Scope, receive: Receive, send: Send) -> _Entry | None:
        """Pass the request through, streaming the answer to the client, and keep a copy when it may be stored."""
        start: dict[str, Any] = {}
        chunks: list[bytes] = []
        size = 0
        keep = True

        async def capture(message: MutableMapping[str, Any]) -> None:
            nonlocal size, keep
            if message["type"] == "http.response.start":
                headers = list(message.get("headers") or [])
                status = int(message["status"])
                ctype = (_header(headers, b"content-type") or b"").lower()
                keep = (
                    status == 200
                    and ctype.startswith(b"application/json")
                    and _header(headers, b"set-cookie") is None
                    and _header(headers, b"content-encoding") is None
                )
                if keep:
                    if _header(headers, b"cache-control") is None:
                        ttl = int(self.config.ttl_s)
                        headers.append(
                            (
                                b"cache-control",
                                f"public, max-age={min(60, ttl)}, s-maxage={ttl}".encode(),
                            )
                        )
                    start.update(status=status, headers=list(headers))
                headers.append((b"x-cache", b"MISS"))
                message = {**message, "headers": headers}
            elif message["type"] == "http.response.body" and keep:
                body = message.get("body", b"")
                size += len(body)
                if size > self.config.max_entry_bytes:
                    keep = False
                    chunks.clear()
                else:
                    chunks.append(body)
            await send(message)

        await self.app(scope, receive, capture)
        if not keep or not start:
            return None
        return _Entry(
            status=start["status"],
            headers=start["headers"],
            body=b"".join(chunks),
            expires=self.clock() + self._ttl(),
        )

    async def _replay(self, entry: _Entry, send: Send, state: bytes) -> None:
        headers = [(k, v) for k, v in entry.headers if k.lower() != b"content-length"]
        headers += [
            (b"content-length", str(len(entry.body)).encode()),
            (b"x-cache", state),
        ]
        await send(
            {"type": "http.response.start", "status": entry.status, "headers": headers}
        )
        await send(
            {"type": "http.response.body", "body": entry.body, "more_body": False}
        )
