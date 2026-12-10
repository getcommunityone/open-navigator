"""GET /api/data-centers/unit-readings (#3006): a state's map numbers from the unit readings, never a guess."""
from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import data_center_unit_readings as ur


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


def _get(monkeypatch, conn: _Conn, params: dict | None = None) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(ur, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(ur.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/data-centers/unit-readings", params=params)

    return asyncio.run(go())


READ_AT = datetime(2026, 12, 10, 6, 7, tzinfo=UTC)


def _row(place_key: str, **kw: Any) -> dict[str, Any]:
    """A data_center_place_reading row joined to jurisdictions. Test stand-ins, not warehouse figures."""
    base: dict[str, Any] = {f: 0 for f in ur.COUNT_FIELDS}
    placed = place_key != ur.UNPLACED_KEY
    base.update(
        place_key=place_key, state="Testland", jurisdiction_id=place_key if placed else None,
        jurisdiction_name="Town A" if placed else None, jurisdiction_type="city" if placed else None,
        county_geoid="99001" if placed else None, geoid="9900001" if placed else None,
        latitude=1.5 if placed else None, longitude=-2.5 if placed else None,
        first_meeting_date=date(2026, 1, 5), last_meeting_date=date(2026, 6, 9), last_read_at=READ_AT,
    )
    base.update(kw)
    return base


def test_state_counts_places_and_unplaced(monkeypatch) -> None:
    rows = [
        _row("town_a", discussion_meetings=3, discussion_meetings_youtube=2, discussion_meetings_openpublica=1,
             meetings_with_public_comment=2, public_comments=9, comments_for=1, comments_against=5, comments_question=1,
             comments_neutral=0, comments_unclear=2, public_questions=3, summary_comments=4, summary_against=3, summary_unclear=1),
        _row("town_b", discussion_meetings=0, meetings_unclear=2),
        _row(ur.UNPLACED_KEY, discussion_meetings=1, discussion_meetings_youtube=1, last_read_at=None),
    ]
    conn = _Conn(rows)
    r = _get(monkeypatch, conn, {"state": "al"})
    assert r.status_code == 200
    body = r.json()
    assert conn.calls[0][1] == ("AL",)
    assert body["available"] is True and body["state_code"] == "AL" and body["state"] == "Testland"
    # Totals are every row, the unplaced one included; meetings and public comments stay separate counts.
    assert body["totals"]["discussion_meetings"] == 4
    assert body["totals"]["meetings_unclear"] == 2
    assert body["totals"]["public_comments"] == 9
    t = body["totals"]
    assert t["public_comments"] == t["comments_for"] + t["comments_against"] + t["comments_question"] + t["comments_neutral"] + t["comments_unclear"]
    # The AI summary's comments are their own count, never inside the public comments.
    assert t["summary_comments"] == 4 and t["summary_against"] == 3
    # A meeting that matches no county is in the totals and in no place.
    assert body["unplaced"]["discussion_meetings"] == 1
    assert [p["jurisdiction_id"] for p in body["by_place"]] == ["town_a"]
    place = body["by_place"][0]
    assert place["county_geoid"] == "99001" and place["geoid"] == "9900001"
    assert (place["latitude"], place["longitude"]) == (1.5, -2.5)
    assert place["comments_against"] == 5 and place["comments_unclear"] == 2
    assert place["first_meeting_date"] == "2026-01-05"
    assert body["last_read_at"].startswith("2026-12-10T06:07")


def test_a_place_with_no_confirmed_meeting_is_not_listed(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn([_row("town_a", discussion_meetings=2), _row("town_b", meetings_unclear=1)]), {"state": "AL"}).json()
    assert [p["jurisdiction_id"] for p in body["by_place"]] == ["town_a"]
    assert body["unplaced"] is None


def test_no_rows_is_unavailable_not_zero(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn([]), {"state": "TX"}).json()
    assert body == {"state_code": "TX", "state": None, "available": False, "totals": None, "unplaced": None, "by_place": [], "last_read_at": None}


def test_rows_with_nothing_counted_are_unavailable(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn([_row("town_a")]), {"state": "TX"}).json()
    assert body["available"] is False and body["totals"] is None and body["by_place"] == []


def test_missing_table_is_unavailable(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(missing=True), {"state": "AL"})
    assert r.status_code == 200
    assert r.json()["available"] is False


def test_state_is_required_and_must_be_a_code(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn([]), {}).status_code == 422
    assert _get(monkeypatch, _Conn([]), {"state": "Alabama"}).status_code == 400


def test_sql_reads_the_served_mart_only() -> None:
    sql = ur.PLACE_READING_SQL
    assert "FROM data_center_place_reading r" in sql and "WHERE r.state_code = $1" in sql
    # Counts only: the route reads no unit text, no speaker and no bronze table.
    for forbidden in ("bronze", "unit_text", "intro_name", "speaker"):
        assert forbidden not in sql
    for field in ur.COUNT_FIELDS:
        assert f"r.{field}" in sql
