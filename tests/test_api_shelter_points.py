"""GET /api/homeless-resources/shelter-points (#2675): mapped shelters for the story map, never a withheld one."""
from __future__ import annotations

import asyncio
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import homeless_resources as sp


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


def _get(monkeypatch, conn: _Conn, params: dict | None = None, path: str = "shelter-points") -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(sp, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(sp.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(f"/api/homeless-resources/{path}", params=params)

    return asyncio.run(go())


def _row(**kw) -> dict[str, Any]:
    base = {
        "resource_id": "hsd-1", "name": "Hope House", "latitude": 33.2, "longitude": -87.3, "state_code": "AL",
        "city": "Tuscaloosa", "address": "1 Main St", "phone": "205-555-0100", "website_url": "https://hope.example",
        "source": "HomelessShelterDirectory.org", "attribution": "Listing from HomelessShelterDirectory.org",
        "source_url": "https://homelessshelterdirectory.org/x", "location_withheld": False,
    }
    base.update(kw)
    return base


def test_points_lean_and_sourced(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(rows=[_row(), _row(resource_id="hsd-2", phone=None)]))
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True and body["total"] == 2 and body["state_code"] is None
    assert body["items"][0] == {
        "id": "hsd-1", "name": "Hope House", "latitude": 33.2, "longitude": -87.3, "state_code": "AL",
        "city": "Tuscaloosa", "address": "1 Main St", "phone": "205-555-0100", "website_url": "https://hope.example",
        "source": "HomelessShelterDirectory.org", "attribution": "Listing from HomelessShelterDirectory.org",
        "source_url": "https://homelessshelterdirectory.org/x",
    }


def test_withheld_shelters_are_never_selected_returned_or_counted(monkeypatch) -> None:
    conn = _Conn(rows=[_row(), _row(resource_id="dv-1", name="Safe Place", location_withheld=True)])
    body = _get(monkeypatch, conn).json()
    sql, _ = conn.calls[0]
    # Left out in the query (shelters only, withheld never, coordinates required) ...
    assert "is_shelter IS TRUE" in sql and "location_withheld IS NOT TRUE" in sql and "latitude IS NOT NULL" in sql
    # ... and, should a row ever slip through, left out of the response and the count.
    assert [i["id"] for i in body["items"]] == ["hsd-1"] and body["total"] == 1
    assert "Safe Place" not in str(body)


def test_state_filter_and_unpublished(monkeypatch) -> None:
    conn = _Conn(rows=[_row()])
    body = _get(monkeypatch, conn, {"state": "al"}).json()
    assert body["state_code"] == "AL" and conn.calls[0][1] == ("AL",)
    r = _get(monkeypatch, _Conn(missing=True))
    assert r.status_code == 200 and r.json()["available"] is False and r.json()["items"] == []


def test_state_counts_use_the_same_rule_as_the_points(monkeypatch) -> None:
    """#5250, #5103: the tile's count and the map's points come from the same rows, private shelters in neither."""
    rows = [
        _row(),
        _row(resource_id="hsd-2", name="Second House"),
        _row(resource_id="hsd-3", name="No State", state_code=None),
        _row(resource_id="dv-1", name="Testville Domestic Violence Shelter", state_code="GA"),
        _row(resource_id="dv-2", name="Safe Place", location_withheld=True),
    ]
    conn = _Conn(rows=rows)
    body = _get(monkeypatch, conn, path="shelter-states").json()
    points = _get(monkeypatch, _Conn(rows=rows)).json()
    assert body == {"available": True, "total": 3, "states": [{"state_code": "AL", "shelters": 2}]}
    assert body["total"] == points["total"]
    assert conn.calls[0] == (sp._SHELTER_POINTS_SQL, (None,))
    r = _get(monkeypatch, _Conn(missing=True), path="shelter-states")
    assert r.status_code == 200 and r.json() == {"available": False, "total": 0, "states": []}
