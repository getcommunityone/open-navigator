"""Row count and newest load date of each source's bronze tables, for the Data sources panel (#4089).

Both need a full read of the table, and the largest has 40 million rows. So each result is saved with the table's write
counters, and a table is read again only when those change, and not again straight away while a loader is writing to it
(``_resting``). Reads run on one background thread: the page gets the saved
values at once and asks again while ``pending`` is true. Nothing is estimated; an unknown value is None.
"""
from __future__ import annotations

import json
import threading
import time
from collections.abc import Mapping, Sequence
from contextlib import closing
from pathlib import Path
from typing import Any

from ingestion.sources.registry import LOADED_COLUMNS
from loguru import logger

#: One table may take this long; past it the values stay unknown and the next visit tries again.
STATEMENT_TIMEOUT_MS = 600_000
_DATE_TYPES = ("date", "timestamp with time zone", "timestamp without time zone")
_lock = threading.Lock()


def pick_loaded_column(wanted: str, columns: Mapping[str, str]) -> str | None:
    """The column that says when the table was loaded, from its ``{column: data type}``. None when it has none."""
    for name in (wanted,) if wanted else LOADED_COLUMNS:
        if columns.get(name) in _DATE_TYPES:
            return name
    return None


def _resting(saved: Mapping[str, Any], now: float) -> bool:
    """True for a while after a read: a minute, or 100 times as long as the read took, so a table that is written all day
    (or one that can't be read) isn't scanned on every page poll."""
    return now - float(saved.get("read_at") or 0) < max(60.0, 100 * float(saved.get("seconds") or 0))


def read_cache(path: Path) -> dict[str, dict[str, Any]]:
    try:
        data = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_cache(path: Path, data: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, sort_keys=True))
    tmp.replace(path)


def _signatures(cur, tables: Sequence[str]) -> dict[str, str]:
    """Changes whenever a table is written, emptied or rebuilt. A missing table has no entry."""
    cur.execute(
        """
        SELECT c.relname, concat_ws('/', c.oid, c.relfilenode, pg_stat_get_tuples_inserted(c.oid),
                                    pg_stat_get_tuples_updated(c.oid), pg_stat_get_tuples_deleted(c.oid))
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'bronze' AND c.relname = ANY(%s)
        """,
        [list(tables)],
    )
    return dict(cur.fetchall())


def _read_table(cur, table: str, wanted: str) -> dict[str, Any]:
    cur.execute(
        "SELECT column_name, data_type FROM information_schema.columns WHERE table_schema = 'bronze' AND table_name = %s",
        [table],
    )
    col = pick_loaded_column(wanted, dict(cur.fetchall()))
    # table and column come from the registry and the catalog, never from the request
    newest = f'max("{col}")::date::text' if col else "NULL::text"
    cur.execute(f'SELECT count(*), {newest} FROM bronze."{table}"')
    rows, loaded = cur.fetchone()
    return {"rows": int(rows), "loaded": loaded}


def _refresh(dsn: str, todo: Sequence[tuple[str, str]], path: Path, connect) -> None:
    """Read each table in ``todo`` and save its values as soon as they are known. Holds ``_lock``, taken by the caller."""
    try:
        with closing(connect(dsn)) as conn:
            conn.autocommit = True
            with conn.cursor() as cur:
                cur.execute(f"SET statement_timeout = {STATEMENT_TIMEOUT_MS}")
                cur.execute("SET default_transaction_read_only = on")
                for table, wanted in todo:
                    sig = _signatures(cur, [table]).get(table)  # before the read: a write during it means read again
                    if sig is None:
                        continue
                    began = time.time()
                    try:
                        values = _read_table(cur, table, wanted)
                    except Exception as exc:  # noqa: BLE001 - one slow or locked table must not stop the rest
                        logger.warning("source table {} not read: {}", table, exc)
                        sig, values = "", {"rows": None, "loaded": None}  # no signature: tried again after its rest
                    now = time.time()
                    entry = {"sig": sig, "column": wanted, "read_at": now, "seconds": round(now - began, 1), **values}
                    _write_cache(path, {**read_cache(path), table: entry})
    except Exception as exc:  # noqa: BLE001 - the panel keeps the last saved values
        logger.warning("source table dates unavailable: {}", exc)
    finally:
        _lock.release()


def _connect(dsn: str):
    import psycopg2

    return psycopg2.connect(dsn, connect_timeout=3)


def _start(target, args) -> None:
    threading.Thread(target=target, args=args, name="source-table-stats", daemon=True).start()


def table_stats(
    wanted: Mapping[str, str], dsn: str | None, path: Path, *, connect=_connect, start=_start
) -> tuple[dict[str, dict[str, Any]], bool]:
    """``{table: {"rows", "loaded"}}`` for each ``{table: loaded column, or "" to find it by name}``, and whether newer values are being read.

    ``dsn`` is the local warehouse or None; with None, or when it can't be reached, every value is None, so the page
    never shows numbers for a database it isn't looking at.
    """
    out: dict[str, dict[str, Any]] = {t: {"rows": None, "loaded": None} for t in wanted}
    if dsn is None:
        return out, False
    try:
        with closing(connect(dsn)) as conn, conn.cursor() as cur:
            sigs = _signatures(cur, list(wanted))
    except Exception as exc:  # noqa: BLE001 - degrade to unknown, never invented
        logger.warning("source row counts unavailable: {}", exc)
        return out, False
    saved, todo = read_cache(path), []
    for table, col in wanted.items():
        if table not in sigs:
            continue  # the table doesn't exist (any more): unknown, whatever was saved
        old = saved.get(table) or {}
        if old:
            out[table] = {"rows": old.get("rows"), "loaded": old.get("loaded")}
        if old.get("column") != col or (old.get("sig") != sigs[table] and not _resting(old, time.time())):
            todo.append((table, col))
    if not todo:
        return out, False
    if _lock.acquire(blocking=False):
        start(_refresh, (dsn, todo, path, connect))
    return out, True
