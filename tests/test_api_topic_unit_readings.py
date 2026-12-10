"""GET /api/topics/{topic_slug}/unit-readings (#3025): a topic's map numbers for a state, never a guess."""
from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import data_center_unit_readings as dc
from api.routes import topic_unit_readings as ur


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
    # The topic and the state are both bound parameters, in that order.
    assert conn.calls[0][1] == ("short-term-rentals", "AL")


def test_a_topic_with_no_readings_is_unavailable_not_zero(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn([]), slug="pickleball", params={"state": "AL"}).json()
    assert body["available"] is False and body["totals"] is None and body["by_place"] == []
    assert body["topic_slug"] == "pickleball" and body["topic_id"] is None


def test_missing_table_is_unavailable(monkeypatch) -> None:
    res = _get(monkeypatch, _Conn(missing=True), params={"state": "AL"})
    assert res.status_code == 200
    assert res.json()["available"] is False


def test_bad_state_and_bad_slug_are_refused(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn([]), params={}).status_code == 422
    assert _get(monkeypatch, _Conn([]), params={"state": "Alabamaa"}).status_code == 400
    assert _get(monkeypatch, _Conn([]), slug="Short_Term;drop", params={"state": "AL"}).status_code == 400


def test_sql_reads_the_served_mart_only() -> None:
    sql = ur.TOPIC_PLACE_READING_SQL.lower()
    assert "from topic_place_reading" in sql and "join jurisdictions" in sql
    for schema in ("bronze.", "gold.", "intermediate."):
        assert schema not in sql
    assert "$1" in sql and "$2" in sql
