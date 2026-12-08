"""GET /api/data-centers/site-points (#2233): every mapped data center site, lean, for the map's locations layer."""
from __future__ import annotations

import asyncio
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import data_center_site_points as sp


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

    monkeypatch.setattr(sp, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(sp.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/data-centers/site-points", params=params)

    return asyncio.run(go())


def _row(**kw) -> dict[str, Any]:
    base = {
        "data_center_site_id": "s1", "site_name": "Delta Forge 2", "status": "planned", "latitude": 33.2,
        "longitude": -87.3, "operator": "Applied Digital", "state_code": "AL", "source_name": "Epoch AI",
        "license": "CC BY 4.0", "city": "Brookwood", "address": None,
        "source_url": "https://suedatacenters.org/data-centers/x",
    }
    base.update(kw)
    return base


def test_national_points_lean_and_sourced(monkeypatch) -> None:
    conn = _Conn(rows=[_row(), _row(data_center_site_id="s2", status="operating", source_name="US Data Center Registry (SueDataCenters.org)")])
    r = _get(monkeypatch, conn)
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True and body["total"] == 2 and body["state_code"] is None
    assert body["items"][0] == {
        "id": "s1", "name": "Delta Forge 2", "status": "planned", "latitude": 33.2, "longitude": -87.3,
        "operator": "Applied Digital", "state_code": "AL", "source_name": "Epoch AI", "license": "CC BY 4.0",
        # The street map's pin popup (#2279): the place, the address when the source has one, and the source page.
        "city": "Brookwood", "address": None, "source_url": "https://suedatacenters.org/data-centers/x",
    }
    sql, params = conn.calls[0]
    assert params == (None,)
    # Only drawable sites: a live status and coordinates.
    assert "latitude IS NOT NULL" in sql and "'cancelled'" not in sql and "status IN" in sql


def test_state_filter_and_unpublished(monkeypatch) -> None:
    conn = _Conn(rows=[_row()])
    body = _get(monkeypatch, conn, {"state": "al"}).json()
    assert body["state_code"] == "AL" and conn.calls[0][1] == ("AL",)
    r = _get(monkeypatch, _Conn(missing=True))
    assert r.status_code == 200 and r.json()["available"] is False and r.json()["items"] == []
