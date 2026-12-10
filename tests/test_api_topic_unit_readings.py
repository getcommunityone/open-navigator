"""GET /api/topics/{topic_slug}/unit-readings (#3025, #3036): a topic's map numbers for a state and a period, never a guess."""
from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, timedelta
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import data_center_unit_readings as dc
from api.routes import topic_unit_readings as ur

TODAY = date(2026, 12, 10)


class _Conn:
    def __init__(self, rows=None, missing=False):
        self.rows = rows or []
        self.missing = missing
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("missing")
        return self.rows


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *a):
        return False


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


def _get(monkeypatch, conn: _Conn, slug: str = "short-term-rentals", params: dict | None = None) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(ur, "get_db_pool", pool)
    monkeypatch.setattr(ur, "_today", lambda: TODAY)
    app = FastAPI()
    app.include_router(ur.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(f"/api/topics/{slug}/unit-readings", params=params)

    return asyncio.run(go())


def _row(place_key: str, **over: Any) -> dict[str, Any]:
    row: dict[str, Any] = {f: 0 for f in dc.COUNT_FIELDS}
    row.update(
        topic_id=100003,
        place_key=place_key,
        state="Alabama",
        jurisdiction_id=None if place_key == "unplaced" else place_key,
        jurisdiction_name=None if place_key == "unplaced" else "Gulf Shores",
        jurisdiction_type=None if place_key == "unplaced" else "city",
        county_geoid=None if place_key == "unplaced" else "01003",
        geoid=None if place_key == "unplaced" else "0132272",
        latitude=None,
        longitude=None,
        first_meeting_date=date(2026, 1, 5),
        last_meeting_date=date(2026, 6, 2),
        last_read_at=datetime(2026, 12, 10, 12, 0, tzinfo=UTC),
        # Meetings the place has at any time, whatever the period asked for.
        any_time=1,
    )
    row.update(over)
    return row


def test_topic_counts_for_a_state(monkeypatch) -> None:
    conn = _Conn(
        [
            _row("c-gulf", discussion_meetings=4, public_comments=5, comments_for=1, comments_against=3, comments_unclear=1),
            _row("unplaced", discussion_meetings=1),
        ]
    )
    res = _get(monkeypatch, conn, params={"state": "al"})
    assert res.status_code == 200
    body = res.json()
    assert body["topic_slug"] == "short-term-rentals" and body["topic_id"] == 100003
    assert body["available"] is True and body["state_code"] == "AL"
    assert body["totals"]["discussion_meetings"] == 5 and body["totals"]["comments_against"] == 3
    assert body["unplaced"]["discussion_meetings"] == 1
    assert [p["jurisdiction_id"] for p in body["by_place"]] == ["c-gulf"]
    # The topic, the state and the period's first day are bound parameters, in that order. No window: the past 92 days.
    assert conn.calls[0][1] == ("short-term-rentals", "AL", TODAY - timedelta(days=92))
    assert body["window"] == "quarter" and body["since"] == "2026-09-09"


def test_the_window_sets_the_first_day_counted(monkeypatch) -> None:
    for window, since in (("quarter", date(2026, 9, 9)), ("year", date(2025, 12, 9)), ("all", None)):
        conn = _Conn([_row("c-gulf", discussion_meetings=2)])
        body = _get(monkeypatch, conn, params={"state": "AL", "window": window}).json()
        assert conn.calls[0][1] == ("short-term-rentals", "AL", since)
        assert body["window"] == window
        assert body["since"] == (since.isoformat() if since else None)
    assert _get(monkeypatch, _Conn([]), params={"state": "AL", "window": "decade"}).status_code == 400


def test_a_period_with_no_meeting_is_available_with_zero_counts(monkeypatch) -> None:
    # The state has unit readings (any_time), but nothing dated in the period: zero counts and no places, and still
    # available, so the page can say "nothing in the past 3 months" and never take it for a state we don't cover.
    conn = _Conn([_row("c-gulf", any_time=4), _row("unplaced", any_time=0)])
    body = _get(monkeypatch, conn, params={"state": "AL", "window": "quarter"}).json()
    assert body["available"] is True
    assert body["totals"]["discussion_meetings"] == 0 and body["totals"]["public_comments"] == 0
    assert body["by_place"] == [] and body["unplaced"] is None


def test_a_topic_with_no_readings_is_unavailable_not_zero(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn([]), slug="pickleball", params={"state": "AL"}).json()
    assert body["available"] is False and body["totals"] is None and body["by_place"] == []
    assert body["topic_slug"] == "pickleball" and body["topic_id"] is None
    # Rows that hold nothing at any time (only meetings read as not about the topic) are not coverage either.
    body = _get(monkeypatch, _Conn([_row("c-gulf", any_time=0)]), params={"state": "AL", "window": "all"}).json()
    assert body["available"] is False and body["totals"] is None


def test_missing_table_is_unavailable(monkeypatch) -> None:
    res = _get(monkeypatch, _Conn(missing=True), params={"state": "AL"})
    assert res.status_code == 200
    assert res.json()["available"] is False and res.json()["window"] == "quarter"


def test_bad_state_and_bad_slug_are_refused(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn([]), params={}).status_code == 422
    assert _get(monkeypatch, _Conn([]), params={"state": "Alabamaa"}).status_code == 400
    assert _get(monkeypatch, _Conn([]), slug="Short_Term;drop", params={"state": "AL"}).status_code == 400


def test_sql_reads_the_served_mart_only_and_counts_by_meeting_day() -> None:
    sql = ur.TOPIC_MEETING_READING_SQL.lower()
    assert "from topic_meeting_reading" in sql and "join jurisdictions" in sql
    for schema in ("bronze.", "gold.", "intermediate."):
        assert schema not in sql
    assert "$1" in sql and "$2" in sql
    # The period is one bound day, compared to the day of the meeting; null (all time) keeps a meeting with no date.
    assert "($3::date is null or r.meeting_date >= $3::date)" in sql
    # Every count a place carries is in the query, so the response has no count the period does not cover.
    for field in dc.COUNT_FIELDS:
        assert f" as {field}" in sql
    assert "group by r.place_key" in sql


def test_the_windows_are_the_days_the_lenses_use() -> None:
    from api.routes import lenses

    for window in ("quarter", "year", "all"):
        assert ur.WINDOW_DAYS[window] == lenses._WINDOW_DAYS[window]
    assert ur.DEFAULT_WINDOW == "quarter"
