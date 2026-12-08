"""GET /api/topics/{topic}/moving (#2182): places active on a topic in the last weeks, from our own meetings."""
from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api import privacy_redaction
from api.routes import topic_moving as tm


class _Conn:
    def __init__(self, rows=None, topic=None, missing=False):
        self.rows = rows or []
        self.topic = topic if topic is not None else {"topic_id": 100018, "query_id": "homelessness-and-shelters"}
        self.missing = missing
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("missing")
        return self.rows if sql is tm._MEETINGS_SQL else []

    async def fetchrow(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return self.topic if sql is tm._TOPIC_SQL else None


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


def _get(monkeypatch, conn: _Conn, path: str, params: dict | None = None) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    async def no_officials():
        return None

    monkeypatch.setattr(tm, "get_db_pool", pool)
    monkeypatch.setattr(privacy_redaction, "ensure_officials", no_officials)
    app = FastAPI()
    app.include_router(tm.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(path, params=params)

    return asyncio.run(go())


def _m(**kw) -> dict[str, Any]:
    base = {
        "video_id": "v1", "state_code": "FL", "state": "Florida", "jurisdiction_name": "Ocala",
        "event_date": date(2026, 11, 16), "event_title": "City Council", "video_url": "https://youtu.be/v1",
        "evidence_passage": "removals of <mark>encampments</mark>", "acted_label": None, "moving_label": None,
        "both_heard": None, "public_for": None, "public_against": None
    }
    base.update(kw)
    return base


def test_status_strongest_first() -> None:
    assert tm.place_status([_m(acted_label="adopted"), _m(both_heard=True)])[0] == "acted"
    s, basis = tm.place_status([_m(both_heard=True), _m(moving_label="continued")])
    assert s == "active_debate" and basis == "The public spoke on both sides on Nov 16, 2026."
    s, basis = tm.place_status([_m(public_for=True, event_date=date(2026, 11, 2)), _m(public_against=True)])
    assert s == "active_debate" and "for it on Nov 2, 2026 and against it on Nov 16, 2026" in basis
    s, basis = tm.place_status([_m(moving_label="referred_or_studied")])
    assert s == "moving" and basis == "On the agenda on Nov 16, 2026: referred or studied."
    s, basis = tm.place_status([_m(), _m(video_id="v2")])
    assert s == "came_up" and basis.startswith("Came up in 2 meetings")
    # One side only is not a debate.
    assert tm.place_status([_m(public_against=True)])[0] == "came_up"


def test_places_grouped_ordered_and_sourced(monkeypatch) -> None:
    conn = _Conn(rows=[
        _m(),
        _m(video_id="v2", jurisdiction_name="Tulare County", state_code="CA", state="CA", event_date=date(2026, 11, 17),
           both_heard=True, event_title="Homeless Task Force", video_url="https://youtu.be/v2"),
        _m(video_id="v3", jurisdiction_name="Tulare County", state_code="CA", state="CA", event_date=date(2026, 11, 3),
           ),
        _m(video_id="v4", jurisdiction_name="Miami-Dade County", state_code="FL", event_date=date(2026, 11, 19),
           acted_label="adopted_with_changes", video_url="https://youtu.be/v4"),
    ])
    r = _get(monkeypatch, conn, "/api/topics/homelessness-and-shelters/moving")
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True and body["days"] == 45 and body["total_places"] == 3
    assert body["counts"] == {"acted": 1, "active_debate": 1, "moving": 0, "came_up": 1}
    assert [p["jurisdiction_name"] for p in body["places"]] == ["Miami-Dade County", "Tulare County", "Ocala"]
    tulare = body["places"][1]
    assert tulare["meetings"] == 2 and tulare["latest_date"] == "2026-11-17" and tulare["state"] == "California"
    assert tulare["source_url"] == "https://youtu.be/v2"
    assert body["places"][0]["status_basis"] == "A body adopted with changes an item on it on Nov 19, 2026."
    assert "<mark>encampments</mark>" in body["places"][2]["evidence_passage"]
    _, params = next(c for c in conn.calls if c[0] is tm._MEETINGS_SQL)
    assert params == (100018, None, 45)


def test_state_scope_days_and_limit(monkeypatch) -> None:
    rows = [_m(video_id=f"v{i}", jurisdiction_name=f"Town {i}") for i in range(5)]
    body = _get(monkeypatch, _Conn(rows=rows), "/api/topics/100018/moving", {"state": "fl", "days": 30, "limit": 2}).json()
    assert body["state_code"] == "FL" and body["state"] == "Florida" and body["total_places"] == 5 and len(body["places"]) == 2


def test_errors_and_unpublished(monkeypatch) -> None:
    conn = _Conn()
    conn.topic = None
    assert _get(monkeypatch, conn, "/api/topics/nope/moving").status_code == 404
    assert _get(monkeypatch, _Conn(), "/api/topics/x/moving", {"days": 3}).status_code == 422
    r = _get(monkeypatch, _Conn(missing=True), "/api/topics/x/moving")
    assert r.status_code == 200 and r.json()["available"] is False
