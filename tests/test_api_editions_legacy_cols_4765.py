"""Fallback when weekly_edition_item lacks start_time/location columns (#4765)."""

import asyncio
from datetime import date

import asyncpg

from api.routes.editions import (
    LINES_LEGACY_SQL,
    LINES_SQL,
    LIVE_LINES_LEGACY_SQL,
    LIVE_LINES_SQL,
    fetch_edition_lines,
)


class _Conn:
    def __init__(self, fail_first: bool = False):
        self.fail_first = fail_first
        self.calls: list[str] = []

    async def fetch(self, sql: str, *args):
        self.calls.append(sql)
        if self.fail_first and len(self.calls) == 1:
            raise asyncpg.exceptions.UndefinedColumnError("column i.start_time does not exist")
        return [{"weekly_edition_item_id": "1", "start_time": None, "location": None}]


def test_fetch_edition_lines_falls_back_on_missing_columns():
    conn = _Conn(fail_first=True)
    rows = asyncio.run(fetch_edition_lines(conn, "tuscaloosa_0177256", date(2026, 12, 7)))
    assert len(rows) == 1
    assert conn.calls == [LINES_SQL, LINES_LEGACY_SQL]
    assert "NULL::text AS start_time, NULL::text AS location" in LINES_LEGACY_SQL


def test_fetch_edition_lines_live_falls_back_on_missing_columns():
    conn = _Conn(fail_first=True)
    rows = asyncio.run(fetch_edition_lines(conn, "tuscaloosa_0177256", date(2026, 12, 7), live=True))
    assert len(rows) == 1
    assert conn.calls == [LIVE_LINES_SQL, LIVE_LINES_LEGACY_SQL]
    assert "NULL::text AS start_time, NULL::text AS location" in LIVE_LINES_LEGACY_SQL
