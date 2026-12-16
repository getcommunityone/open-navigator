"""A bounded in-process cache for ``GET /api/search`` answers (#4139).

The response cache middleware leaves ``/api/search`` out because it takes free text, so a repeated search ran every
query again, and woke Lakebase when it was asleep. This cache keeps the route's own answer for a few minutes:

- **Key:** the normalized parameters (``q`` trimmed, lowercased and with internal whitespace collapsed; ``types``
  split, de-duplicated and sorted; every other parameter as given) plus the served data version the response cache
  middleware already holds in memory. Reading the version runs no SQL. A publish that pushes a new version
  (``POST /api/admin/cache-version``) clears this cache through ``clear_inner_caches``, and the version in the key
  keeps an older answer from being served under a newer version in another worker.
- **Bounded:** at most ``SEARCH_CACHE_MAX_ENTRIES`` (default 512, as ``api/ttl_cache.py``), least recently used first
  out. Entries live ``SEARCH_CACHE_TTL_S`` seconds (default 300; ``0`` turns the cache off).
- **Only whole answers.** A search whose leg failed or timed out leaves a key out of ``type_totals`` (#2124); that
  answer is served but never kept, so a slow moment isn't repeated for five minutes. Error responses are never kept.
- **Nothing per reader.** ``/api/search`` takes no session, cookie or user, so its answer is the same for every reader.
  The cache refuses a route that declares a ``Request`` or user parameter (``cached_search`` raises at import), so a
  reader-specific answer can't be shared by accident.
- **Concurrent identical requests share one run** (the same in-flight dedupe as ``api/ttl_cache.py``).

How the search budget works: ``web_docs/docs/development/search-cache-and-query-budget.md``.
"""

from __future__ import annotations

import asyncio
import functools
import inspect
import os
import re
import time
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Hashable
from contextvars import ContextVar
from typing import Any

from loguru import logger

_WS = re.compile(r"\s+")

#: Parameter names that would make an answer depend on who is asking. A cached route may not take any of them.
#: (``session`` is not here: on /api/search it is the legislative session filter, not a sign-in session.)
_READER_PARAMS = frozenset({"request", "user", "current_user", "reader", "viewer"})


def _reader_params(fn: Callable[..., Any]) -> list[str]:
    """Parameters that could tie the answer to the reader: a reader name, a ``Request``, or any ``Depends()``."""
    out = []
    for name, p in inspect.signature(fn).parameters.items():
        default_cls = type(p.default).__name__
        ann = getattr(p.annotation, "__name__", str(p.annotation))
        if (
            name in _READER_PARAMS
            or default_cls in {"Depends", "Security"}
            or ann in {"Request", "WebSocket"}
        ):
            out.append(name)
    return out


_store: OrderedDict[Hashable, tuple[float, Any]] = OrderedDict()
_locks: dict[Hashable, asyncio.Lock] = {}

#: Set by the route when a leg failed or timed out, so this answer is served but not kept.
_degraded: ContextVar[bool] = ContextVar("search_cache_degraded", default=False)

#: Counters for tests and the warm-up doc (hits, misses, skipped).
stats: dict[str, int] = {"hits": 0, "misses": 0, "not_kept": 0}


def _int_env(name: str, default: int) -> int:
    try:
        return max(0, int(os.environ.get(name, str(default))))
    except ValueError:
        return default


def max_entries() -> int:
    return _int_env("SEARCH_CACHE_MAX_ENTRIES", 512)


def ttl_seconds() -> int:
    return _int_env("SEARCH_CACHE_TTL_S", 300)


def clear_search_cache() -> int:
    """Drop every entry (tests, and after a publish). Returns how many were dropped."""
    n = len(_store)
    _store.clear()
    _locks.clear()
    for k in stats:
        stats[k] = 0
    return n


def mark_degraded() -> None:
    """Called by the route when a leg failed or timed out: serve this answer, don't keep it."""
    _degraded.set(True)


def normalize_q(q: Any) -> str | None:
    """``q`` trimmed, lowercased, internal whitespace collapsed; None for a blank query."""
    if q is None:
        return None
    s = _WS.sub(" ", str(q)).strip().lower()
    return s or None


def _normalize_types(types: Any) -> str | None:
    if not types:
        return None
    parts = sorted({t.strip() for t in str(types).split(",") if t.strip()})
    return ",".join(parts) or None


def current_data_version() -> Hashable | None:
    """The data version the response cache middleware holds in memory (no SQL), or None when unknown."""
    try:
        from api.routes.cache_admin import _middleware_refs
    except Exception:  # noqa: BLE001 - no middleware (tests, scripts): unversioned
        return None
    for ref in list(_middleware_refs):
        mw = ref()
        if mw is not None:
            try:
                return mw.current_version  # a property on ResponseCacheMiddleware
            except Exception:  # noqa: BLE001
                return None
    return None


def cache_key(params: dict[str, Any], version: Hashable | None) -> tuple:
    """The cache key: every parameter, normalized, plus the data version."""
    items: list[tuple[str, Any]] = []
    for name in sorted(params):
        value = params[name]
        if name == "q":
            value = normalize_q(value)
        elif name == "types":
            value = _normalize_types(value)
        elif hasattr(value, "value"):  # enums (BodyType)
            value = value.value
        items.append((name, value))
    return (tuple(items), repr(version))


def _with_callers_query(answer: Any, q: Any) -> Any:
    """A hit echoes the caller's own ``q`` (case kept), not the one that filled the entry."""
    if not isinstance(answer, dict) or q is None:
        return answer
    stored = answer.get("query")
    if isinstance(stored, str) and normalize_q(stored) == normalize_q(q):
        out = dict(answer)
        out["query"] = q
        return out
    return answer


def cached_search(fn: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
    """Wrap an async FastAPI route so identical calls within the TTL are answered from memory.

    FastAPI reads the signature through ``functools.wraps`` (``__wrapped__``), so the route's parameters and their
    documentation are unchanged.
    """
    reader_params = _reader_params(fn)
    if reader_params:
        raise TypeError(
            f"cached_search: {fn.__name__} takes {reader_params}; reader answers are never cached"
        )

    @functools.wraps(fn)
    async def wrapper(**kwargs: Any) -> Any:
        ttl = ttl_seconds()
        if ttl <= 0 or max_entries() <= 0:
            return await fn(**kwargs)
        key = cache_key(kwargs, current_data_version())
        now = time.monotonic()
        hit = _store.get(key)
        if hit and now - hit[0] < ttl:
            _store.move_to_end(key)
            stats["hits"] += 1
            return _with_callers_query(hit[1], kwargs.get("q"))
        lock = _locks.setdefault(key, asyncio.Lock())
        try:
            async with lock:
                hit = _store.get(key)
                if hit and time.monotonic() - hit[0] < ttl:
                    _store.move_to_end(key)
                    stats["hits"] += 1
                    return _with_callers_query(hit[1], kwargs.get("q"))
                stats["misses"] += 1
                token = _degraded.set(False)
                try:
                    answer = await fn(**kwargs)
                    degraded = _degraded.get()
                finally:
                    _degraded.reset(token)
                # Only a whole, successful answer is kept: a JSONResponse is an error (500) and a degraded answer
                # is missing a leg.
                if isinstance(answer, dict) and not degraded:
                    _store[key] = (time.monotonic(), answer)
                    _store.move_to_end(key)
                    while len(_store) > max_entries():
                        _store.popitem(last=False)
                else:
                    stats["not_kept"] += 1
                    logger.debug(
                        "search cache: answer not kept (degraded={})", degraded
                    )
        finally:
            # Also on a 4xx or a cancelled request, so unique failing requests can't grow the lock map.
            if not lock.locked() and _locks.get(key) is lock:
                _locks.pop(key, None)
        return answer

    return wrapper
