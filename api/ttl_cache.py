"""A small in-process response cache with in-flight dedupe for read-only topic routes (#3406).

The values are the route's own response models, so a cached call returns exactly what an uncached call would. Only
successful results are stored: an ``HTTPException`` propagates and nothing is kept. Entries expire after ``ttl`` seconds,
and the map is bounded so a free-text query cannot grow it without limit.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable, Hashable
from typing import Any

_MAX_ENTRIES = 512
_store: dict[Hashable, tuple[float, Any]] = {}
_locks: dict[Hashable, asyncio.Lock] = {}


def clear_ttl_cache() -> None:
    """Drop every entry (tests, and after a data load)."""
    _store.clear()
    _locks.clear()


async def cached_call(key: Hashable, ttl: float, compute: Callable[[], Awaitable[Any]]) -> Any:
    """Return the cached value for ``key`` if fresh, else await ``compute()`` once (concurrent callers share it)."""
    if ttl <= 0:
        return await compute()
    hit = _store.get(key)
    if hit and time.monotonic() - hit[0] < ttl:
        return hit[1]
    lock = _locks.setdefault(key, asyncio.Lock())
    async with lock:
        hit = _store.get(key)
        if hit and time.monotonic() - hit[0] < ttl:
            return hit[1]
        value = await compute()
        if len(_store) >= _MAX_ENTRIES:
            _store.pop(next(iter(_store)), None)
        _store[key] = (time.monotonic(), value)
        return value
