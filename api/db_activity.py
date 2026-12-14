"""When the serving database last answered a real query, so readiness polls needn't wake it (#3539).

Lakebase bills per awake hour, and `/api/ready` used to run ``SELECT 1`` on every poll. The serving asyncpg pool
(``api.routes.search_postgres.get_db_pool``) registers :func:`note_query` as a query logger on each new connection, so
every query it runs records its outcome here: one ``time.monotonic()`` call and no database work.

`/api/ready` skips its own probe when a real query succeeded within the window and no connection-level failure came
after it. Only the outcome and its time are kept: never the query text, its arguments or anything about the caller.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any

from loguru import logger

_last_ok: float | None = None
_last_connection_failure: float | None = None


def _connection_error_types() -> tuple[type[BaseException], ...]:
    """Errors that mean the database itself is unreachable, not that one query was wrong."""
    types: list[type[BaseException]] = [OSError, TimeoutError, asyncio.TimeoutError]
    try:
        from asyncpg import exceptions as pg_exc

        types += [
            pg_exc.PostgresConnectionError,
            pg_exc.InterfaceError,
            pg_exc.CannotConnectNowError,
            pg_exc.AdminShutdownError,
            pg_exc.CrashShutdownError,
        ]
    except Exception as e:  # noqa: BLE001 - asyncpg missing or renamed: fall back to the OS-level errors
        logger.debug(
            "db_activity: asyncpg connection errors unavailable ({})", type(e).__name__
        )
    return tuple(types)


_CONNECTION_ERRORS = _connection_error_types()


def mark_ok(now: float | None = None) -> None:
    """Record that the serving database answered a query."""
    global _last_ok
    _last_ok = time.monotonic() if now is None else now


def mark_connection_failure(now: float | None = None) -> None:
    """Record that the serving database couldn't be reached."""
    global _last_connection_failure
    _last_connection_failure = time.monotonic() if now is None else now


def note_query(record: Any) -> None:
    """asyncpg query logger: record the outcome of one query (its text and arguments are ignored)."""
    exc = getattr(record, "exception", None)
    if exc is None:
        mark_ok()
    elif isinstance(exc, _CONNECTION_ERRORS):
        mark_connection_failure()


def recently_ok(window_seconds: float, now: float | None = None) -> bool:
    """True when a query succeeded within ``window_seconds`` and no connection failure has come since."""
    if window_seconds <= 0 or _last_ok is None:
        return False
    now = time.monotonic() if now is None else now
    if now - _last_ok > window_seconds:
        return False
    return _last_connection_failure is None or _last_connection_failure < _last_ok


async def init_connection(conn: Any) -> None:
    """asyncpg pool ``init`` hook: attach :func:`note_query` to a new connection."""
    try:
        conn.add_query_logger(note_query)
    except Exception as e:  # noqa: BLE001 - an old asyncpg without query loggers: /api/ready just probes every time
        logger.debug("db_activity: query logger not attached ({})", type(e).__name__)


def reset() -> None:
    """Forget every recorded outcome (tests)."""
    global _last_ok, _last_connection_failure
    _last_ok = None
    _last_connection_failure = None
