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
- answered 200, `application/json`, with no `Set-Cookie` and no `Cache-Control: no-store`, and a body no larger than the
  per-entry cap.

The key is the path plus the query string with its parameters sorted. Concurrent misses on one key make a single
upstream call; the others wait for it and are served its answer. Memory is bounded by total bytes, least recently used
first out. Responses carry `X-Cache: HIT|SHARED|MISS`; a cacheable answer without its own `Cache-Control` gets
`public, max-age=60, s-maxage=<ttl>, stale-while-revalidate=300` so a CDN can cache it too, and may serve its copy for
at most five minutes more while it asks for a new one.

An answer that was being read when the data version changed is sent to its reader but never stored (#5947).

Saved answers on disk outlive a restart, so the app may also pass `code_version`, a value that changes when its code does
(#6001). Answers are filed under both versions: after an update, one made by the old code (a field short, say) is not served.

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
  {P}_RESPONSE_CACHE_SHARED_DIR       directory shared across workers on the host (default under tempdir; empty disables)
  {P}_RESPONSE_CACHE_SHARED_MAX_MB    byte cap for the shared directory in MB (default 256)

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
import hashlib
import json
import os
import re
import tempfile
import time
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Hashable, Iterable, MutableMapping
from dataclasses import dataclass, field
from pathlib import Path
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
    # #5947: public routes that change before the next publish (e.g. current_date, recent_transcribed_meeting).
    # They always use the short plain ttl_s, never versioned_ttl_s.
    short_prefixes: tuple[str, ...] = ()
    short_exact: tuple[str, ...] = ()
    # Regexes searched against the path, for a short route inside a long prefix (/api/jurisdictions/{id}/bodies).
    short_patterns: tuple[str, ...] = ()
    # #5947: query parameters whose presence immediately bypasses the cache before cache_key() is computed
    # (e.g. reader GEOIDs and free-text queries never enter cache keys or shared disk cache).
    bypass_query_params: tuple[str, ...] = ()
    # #5947: query parameters that bypass the cache when given more than once: one place is a public page, several are a
    # reader's own list.
    bypass_repeated_params: tuple[str, ...] = ()
    # #3537: second-level on-disk cache shared across worker processes on the same host (None turns it off).
    shared_dir: str | None = None
    shared_max_mb: float = 256.0
    _exclude_re: tuple[re.Pattern[str], ...] = field(init=False, repr=False, compare=False, default=())
    _short_re: tuple[re.Pattern[str], ...] = field(init=False, repr=False, compare=False, default=())
    _bypass_params: frozenset[str] = field(init=False, repr=False, compare=False, default=frozenset())

    def __post_init__(self) -> None:
        # Normalise lists to tuples (the dataclass is frozen and hashable) and compile the excludes once; a bad regex
        # raises re.error here rather than letting a route through that was meant to be excluded.
        object.__setattr__(self, "prefixes", tuple(self.prefixes))
        object.__setattr__(self, "exact", tuple(self.exact))
        object.__setattr__(self, "exclude", tuple(self.exclude))
        object.__setattr__(self, "short_prefixes", tuple(self.short_prefixes))
        object.__setattr__(self, "short_exact", tuple(self.short_exact))
        object.__setattr__(self, "short_patterns", tuple(self.short_patterns))
        object.__setattr__(self, "bypass_query_params", tuple(self.bypass_query_params))
        object.__setattr__(self, "bypass_repeated_params", tuple(self.bypass_repeated_params))
        object.__setattr__(self, "_exclude_re", tuple(re.compile(x) for x in self.exclude))
        object.__setattr__(self, "_short_re", tuple(re.compile(x) for x in self.short_patterns))
        object.__setattr__(self, "_bypass_params", frozenset(self.bypass_query_params))

    def is_short(self, path: str) -> bool:
        """True when `path` is matched by the short-TTL allowlist (always uses plain ttl_s)."""
        return (
            path in self.short_exact
            or any(path.startswith(p) for p in self.short_prefixes)
            or any(r.search(path) for r in self._short_re)
        )

    def matches(self, path: str) -> bool:
        """True when `path` is on the allowlist (long or short): a prefix or exact match, and no exclude regex."""
        if not (
            path in self.exact
            or any(path.startswith(p) for p in self.prefixes)
            or self.is_short(path)
        ):
            return False
        return not any(r.search(path) for r in self._exclude_re)

    def has_bypass_param(self, query_string: bytes) -> bool:
        """True when `query_string` carries a `bypass_query_params` name, or a `bypass_repeated_params` name twice."""
        if not query_string or not (self._bypass_params or self.bypass_repeated_params):
            return False
        names = [k for k, _ in parse_qsl(query_string.decode("latin-1"), keep_blank_values=True)]
        return any(k in self._bypass_params for k in names) or any(names.count(k) > 1 for k in self.bypass_repeated_params)

    @classmethod
    def from_env(
        cls,
        prefix: str,
        *,
        prefixes: Iterable[str],
        exact: Iterable[str] = (),
        exclude: Iterable[str] = (),
        short_prefixes: Iterable[str] = (),
        short_exact: Iterable[str] = (),
        short_patterns: Iterable[str] = (),
        bypass_query_params: Iterable[str] = (),
        bypass_repeated_params: Iterable[str] = (),
        ttl_s: float = 300.0,
        max_mb: float = 128.0,
        versioned_ttl_s: float = 21600.0,
        shared_max_mb: float = 256.0,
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
        raw_shared_dir = os.getenv(f"{prefix}_RESPONSE_CACHE_SHARED_DIR")
        if raw_shared_dir is None:
            chosen_shared_dir: str | None = os.path.join(
                tempfile.gettempdir(), f"open-navigator-response-cache-{prefix.lower()}"
            )
        elif raw_shared_dir.strip() == "":
            chosen_shared_dir = None
        else:
            chosen_shared_dir = raw_shared_dir.strip()
        try:
            chosen_shared_mb = float(env("SHARED_MAX_MB", str(shared_max_mb)))
        except ValueError:
            logger.warning(
                "response cache: bad {}_RESPONSE_CACHE_SHARED_MAX_MB; using {}",
                prefix,
                shared_max_mb,
            )
            chosen_shared_mb = shared_max_mb
        return cls(
            prefixes=chosen,
            ttl_s=max(0.0, ttl),
            max_bytes=max(0, int(mb * 1024 * 1024)),
            enabled=enabled and ttl > 0,
            versioned_ttl_s=max(0.0, vttl),
            exact=chosen_exact,
            exclude=tuple(good_exclude),
            short_prefixes=tuple(short_prefixes),
            short_exact=tuple(short_exact),
            short_patterns=tuple(short_patterns),
            bypass_query_params=tuple(bypass_query_params),
            bypass_repeated_params=tuple(bypass_repeated_params),
            shared_dir=chosen_shared_dir,
            shared_max_mb=max(0.0, chosen_shared_mb),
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


def _version_tag(version: Hashable | None, known: bool) -> str:
    if not known:
        return "unversioned"
    return hashlib.sha256(repr(version).encode("utf-8")).hexdigest()[:16]


class SharedDiskCache:
    """Bounded on-disk response cache shared across worker processes on one machine (#3537).

    Each entry is one atomic file ``<vtag>_<sha256(key)>.cache`` holding a JSON metadata header line
    (status, headers, wall-clock expiry) followed by ``\\n`` and the raw JSON response body.
    """

    def __init__(self, directory: Path, max_bytes: int) -> None:
        self.directory = directory
        self.max_bytes = max_bytes

    def _path(self, vtag: str, key: str) -> Path:
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
        return self.directory / f"{vtag}_{digest}.cache"

    def get(
        self, vtag: str, key: str, *, now_wall: float, clock_now: float
    ) -> _Entry | None:
        path = self._path(vtag, key)
        try:
            raw = path.read_bytes()
            head_b, sep, body = raw.partition(b"\n")
            if not sep:
                return None
            meta = json.loads(head_b.decode("utf-8"))
            expires_wall = float(meta["expires_wall"])
            if expires_wall <= now_wall:
                path.unlink(missing_ok=True)
                return None
            headers = [
                (k.encode("latin-1"), v.encode("latin-1"))
                for k, v in meta["headers"]
            ]
            return _Entry(
                status=int(meta["status"]),
                headers=headers,
                body=body,
                expires=clock_now + (expires_wall - now_wall),
            )
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def put(
        self, vtag: str, key: str, entry: _Entry, *, ttl_s: float, now_wall: float
    ) -> None:
        if self.max_bytes <= 0 or len(entry.body) > self.max_bytes:
            return
        meta = json.dumps(
            {
                "status": entry.status,
                "headers": [
                    [k.decode("latin-1"), v.decode("latin-1")] for k, v in entry.headers
                ],
                "expires_wall": now_wall + ttl_s,
            },
            separators=(",", ":"),
        ).encode("utf-8")
        payload = meta + b"\n" + entry.body
        if len(payload) > self.max_bytes:
            return
        tmp_path: Path | None = None
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                dir=self.directory, prefix=".tmp-", delete=False
            ) as fh:
                tmp_path = Path(fh.name)
                fh.write(payload)
            os.replace(tmp_path, self._path(vtag, key))
            tmp_path = None
            self._prune_size()
        except OSError as exc:
            logger.debug("response cache: shared write skipped ({})", exc)
            if tmp_path is not None:
                tmp_path.unlink(missing_ok=True)

    def clear(self) -> int:
        """Remove every `.cache` file in this directory; returns how many were removed."""
        removed = 0
        try:
            if not self.directory.exists():
                return 0
            for p in self.directory.iterdir():
                if p.name.endswith(".cache"):
                    p.unlink(missing_ok=True)
                    removed += 1
        except OSError:
            return removed
        return removed

    def prune_other_versions(self, current_vtag: str) -> int:
        prefix = f"{current_vtag}_"
        removed = 0
        try:
            if not self.directory.exists():
                return 0
            for p in self.directory.iterdir():
                if p.name.endswith(".cache") and not p.name.startswith(prefix):
                    p.unlink(missing_ok=True)
                    removed += 1
        except OSError:
            return removed
        return removed

    def _prune_size(self) -> None:
        files: list[tuple[float, int, Path]] = []
        total = 0
        try:
            for p in self.directory.iterdir():
                if not p.name.endswith(".cache"):
                    continue
                try:
                    st = p.stat()
                except OSError:
                    continue
                files.append((st.st_mtime, st.st_size, p))
                total += st.st_size
            if total <= self.max_bytes:
                return
            files.sort(key=lambda item: item[0])
            for _, size, p in files:
                if total <= self.max_bytes:
                    break
                p.unlink(missing_ok=True)
                total -= size
        except OSError:
            return


class ResponseCacheMiddleware:
    """Serve stored copies of public JSON answers; see the module docstring for exactly what is cached."""

    def __init__(
        self,
        app: ASGIApp,
        config: ResponseCacheConfig,
        clock: Callable[[], float] = time.monotonic,
        version: Callable[[], Awaitable[Hashable | None]] | None = None,
        wall_clock: Callable[[], float] = time.time,
        initial_version: Hashable | None = None,
        stamp_file: Path | None = None,
        on_init: Callable[[ResponseCacheMiddleware], None] | None = None,
        on_version_change: Callable[[], Any] | None = None,
        code_version: str | None = None,
    ) -> None:
        self.app = app
        self.code_version = code_version
        self.config = config
        self.cache = ResponseCache(config.max_bytes, clock)
        self.clock = clock
        self.wall_clock = wall_clock
        self.version = version
        self.stamp_file = stamp_file
        self.on_version_change = on_version_change
        shared_bytes = max(0, int(config.shared_max_mb * 1024 * 1024))
        self.shared: SharedDiskCache | None = (
            SharedDiskCache(Path(config.shared_dir), shared_bytes)
            if config.shared_dir and shared_bytes > 0
            else None
        )
        self._inflight: dict[str, asyncio.Future[_Entry | None]] = {}
        self._version: Hashable | None = initial_version
        self._version_known = initial_version is not None
        self._version_checked: float | None = None
        self._stamp_sig: tuple[int, int, int] | None = None
        if self.stamp_file is not None:
            self._sync_from_stamp_file(drop_on_change=False)
        if on_init is not None:
            on_init(self)

    @property
    def current_version(self) -> Hashable | None:
        return self._version if self._version_known else None

    def _write_stamp_file(self, version: str) -> None:
        if self.stamp_file is None:
            return
        tmp_path: Path | None = None
        try:
            self.stamp_file.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                dir=self.stamp_file.parent, prefix=".version-", delete=False
            ) as fh:
                tmp_path = Path(fh.name)
                fh.write(version.encode("utf-8"))
            os.replace(tmp_path, self.stamp_file)
            tmp_path = None
            st = self.stamp_file.stat()
            self._stamp_sig = (st.st_mtime_ns, st.st_ino, st.st_size)
        except OSError as exc:
            logger.debug("response cache: stamp file write skipped ({})", exc)
            if tmp_path is not None:
                tmp_path.unlink(missing_ok=True)

    def _sync_from_stamp_file(self, *, drop_on_change: bool = True) -> None:
        """Check local stamp file (stat only, no DB call) so sibling workers see pushed versions (#3551)."""
        if self.stamp_file is None:
            return
        try:
            st = self.stamp_file.stat()
        except OSError:
            return
        sig = (st.st_mtime_ns, st.st_ino, st.st_size)
        if self._stamp_sig == sig:
            return
        try:
            text = self.stamp_file.read_text(encoding="utf-8").strip()
        except OSError:
            return
        self._stamp_sig = sig
        if not text:
            return
        changed = not self._version_known or text != self._version
        if drop_on_change and changed:
            dropped = self.cache.clear()
            if self.on_version_change is not None:
                try:
                    self.on_version_change()
                except Exception as exc:  # noqa: BLE001 - never fail a request on cache-clear hook
                    logger.warning("response cache: on_version_change failed ({})", exc)
            logger.info(
                "response cache: stamp file version changed to {}; dropped {} memory answers",
                text,
                dropped,
            )
        if not self._version_known or drop_on_change:
            self._version, self._version_known = text, True

    def set_version(self, version: Hashable | None) -> int:
        """Set the data version directly (push invalidation, #3551) and drop all cached answers."""
        dropped_mem = self.cache.clear()
        dropped_shared = self.shared.clear() if self.shared is not None else 0
        self._version = version
        self._version_known = version is not None
        self._version_checked = self.clock()
        if version is not None:
            self._write_stamp_file(str(version))
        logger.info(
            "response cache: version set to {!r}; dropped {} memory and {} shared answers",
            version,
            dropped_mem,
            dropped_shared,
        )
        return dropped_mem + dropped_shared

    def _vtag(self) -> str:
        return self._tag(self._version, self._version_known)

    def _tag(self, version: Hashable | None, known: bool) -> str:
        """What saved answers are filed under: the data's version, and the code's when the app gave one (#6001)."""
        tag = _version_tag(version, known)
        return f"{tag}-{_version_tag(self.code_version, True)}" if self.code_version else tag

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
            dropped = self.cache.clear()
            pruned = (
                await asyncio.to_thread(self.shared.prune_other_versions, self._tag(v, True))
                if self.shared is not None
                else 0
            )
            logger.info(
                "response cache: data changed; dropped {} memory and {} shared answers",
                dropped,
                pruned,
            )
        self._version, self._version_known = v, True

    def _ttl(self, path: str = "") -> float:
        if path and self.config.is_short(path):
            return self.config.ttl_s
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
        if self.config.has_bypass_param(scope.get("query_string", b"")):
            return False
        return _header(scope.get("headers") or [], b"authorization") is None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if self.stamp_file is not None and scope.get("type") == "http":
            self._sync_from_stamp_file(drop_on_change=True)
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
            # drops the stale answers before this one is stored or read from the shared cache.
            await self._check_version()
            version = self._vtag()
            if self.shared is not None:
                shared_hit = await asyncio.to_thread(
                    self.shared.get,
                    version,
                    key,
                    now_wall=self.wall_clock(),
                    clock_now=self.clock(),
                )
                if shared_hit is not None and self._vtag() == version:
                    self.cache.put(key, shared_hit)
                    fut.set_result(shared_hit)
                    await self._replay(shared_hit, send, b"SHARED")
                    return
            entry = await self._fetch(scope, receive, send)
            if self._vtag() != version:
                # #5947: read before a publish that has happened since. Its reader has it; nobody else gets it.
                entry = None
            if entry is not None:
                self.cache.put(key, entry)
                if self.shared is not None:
                    await asyncio.to_thread(
                        self.shared.put,
                        version,
                        key,
                        entry,
                        ttl_s=self._ttl(scope.get("path", "")),
                        now_wall=self.wall_clock(),
                    )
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
                    and b"no-store" not in (_header(headers, b"cache-control") or b"").lower()
                )
                if keep:
                    if _header(headers, b"cache-control") is None:
                        ttl = int(self.config.ttl_s)
                        headers.append(
                            (
                                b"cache-control",
                                f"public, max-age={min(60, ttl)}, s-maxage={ttl}, stale-while-revalidate=300".encode(),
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
            expires=self.clock() + self._ttl(scope.get("path", "")),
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
