"""GET /api/alpr-cameras/points (#2229): every mapped license plate reader camera, as lean parallel arrays."""
from __future__ import annotations

import asyncio
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import alpr_camera_points as cp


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

    monkeypatch.setattr(cp, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(cp.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/alpr-cameras/points", params=params)

    return asyncio.run(go())


def _row(camera_id: str, brand: str | None, operator: str | None, lat: float = 33.2098765, lon: float = -87.5691234):
    return {"camera_id": camera_id, "latitude": lat, "longitude": lon, "brand": brand, "operator": operator}


def test_points_are_parallel_arrays_with_shared_name_lists(monkeypatch) -> None:
    rows = [
        _row("node/1", "Flock Safety", "Tuscaloosa Police Department"),
        _row("node/2", "Flock Safety", None),
        _row("way/3", None, "Tuscaloosa Police Department"),
    ]
    conn = _Conn(rows=rows)
    r = _get(monkeypatch, conn)
    assert r.status_code == 200
    b = r.json()
    assert b["available"] is True and b["total"] == 3 and b["state_code"] is None
    assert b["ids"] == ["node/1", "node/2", "way/3"]
    assert b["brands"] == ["Flock Safety"] and b["brand"] == [0, 0, -1]
    assert b["operators"] == ["Tuscaloosa Police Department"] and b["operator"] == [0, -1, 0]
    assert b["lat"][0] == 33.20988 and b["lon"][0] == -87.56912
    assert b["attribution"] == "© OpenStreetMap contributors · DeFlock" and b["license"] == "ODbL"
    sql, params = conn.calls[0]
    assert params == (None,) and "is_listed" in sql


def test_state_filter_and_unpublished(monkeypatch) -> None:
    conn = _Conn(rows=[_row("node/1", None, None)])
    body = _get(monkeypatch, conn, {"state": "al"}).json()
    assert body["state_code"] == "AL" and conn.calls[0][1] == ("AL",)
    r = _get(monkeypatch, _Conn(missing=True))
    assert r.status_code == 200 and r.json()["available"] is False and r.json()["ids"] == []


def _get_states(monkeypatch, conn: _Conn) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(cp, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(cp.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/alpr-cameras/states")

    return asyncio.run(go())


def test_state_counts_for_the_national_bubbles(monkeypatch) -> None:
    rows = [
        {"state_code": "CA", "state": "California", "cameras": 22010, "latitude": 35.123456, "longitude": -119.98765},
        {"state_code": "TX", "state": "Texas", "cameras": 17643, "latitude": 31.0, "longitude": -97.5},
    ]
    b = _get_states(monkeypatch, _Conn(rows=rows)).json()
    assert b["available"] is True and b["total"] == 39653
    assert b["states"][0] == {"state_code": "CA", "state": "California", "cameras": 22010, "latitude": 35.1235, "longitude": -119.9877}
    r = _get_states(monkeypatch, _Conn(missing=True))
    assert r.status_code == 200 and r.json()["available"] is False
