"""Special districts in jurisdiction search, and the function list (#2873). No warehouse: the DB is recorded."""

from __future__ import annotations

import asyncio
import re
from typing import Any

import httpx
from fastapi import FastAPI

from api.routes import search, search_postgres


class _Conn:
    def __init__(self, rows: list[dict[str, Any]] | None = None):
        self.calls: list[tuple[str, tuple]] = []
        self.rows = rows or []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return self.rows


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    class _Acq:
        def __init__(self, conn):
            self.conn = conn

        async def __aenter__(self):
            return self.conn

        async def __aexit__(self, *_):
            return None

    def acquire(self):
        return self._Acq(self.conn)


def _run(monkeypatch, rows=None, **kw):
    conn = _Conn(rows)

    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(search_postgres, "get_db_pool", pool)
    out = asyncio.run(search_postgres.search_jurisdictions_pg(**kw))
    return conn, out


def _placeholders_match(sql: str, params: tuple) -> bool:
    """Postgres rejects a parameter the SQL never uses, and a $n with no value."""
    used = {int(n) for n in re.findall(r"\$(\d+)", sql)}
    return used == set(range(1, len(params) + 1))


def test_districts_only_reads_special_districts_with_every_param_used(monkeypatch):
    conn, _ = _run(monkeypatch, query=None, state="TX", jurisdiction_levels=["special_district"], limit=3)
    sql, params = conn.calls[0]
    assert "FROM special_districts" in sql and "FROM jurisdictions" not in sql
    assert _placeholders_match(sql, params)
    assert "TX" in params


def test_function_filter_returns_districts_only(monkeypatch):
    conn, _ = _run(
        monkeypatch, query="library", state="IL", jurisdiction_levels=["city", "special_district"],
        district_functions=["52"], limit=5,
    )
    sql, params = conn.calls[0]
    assert "FROM special_districts" in sql and "FROM jurisdictions" not in sql
    assert "district_function_code = ANY(" in sql
    assert ["52"] in params
    assert _placeholders_match(sql, params)


def test_mixed_levels_union_both_tables(monkeypatch):
    conn, _ = _run(
        monkeypatch, query="Springfield", state="IL", city="Spring",
        jurisdiction_levels=["city", "special_district"], limit=4,
    )
    sql, params = conn.calls[0]
    assert "FROM jurisdictions" in sql and "FROM special_districts" in sql and "UNION ALL" in sql
    assert "jurisdiction_type IN" in sql
    assert "special_district" not in [p for p in params if isinstance(p, str)]  # not a jurisdictions type
    assert _placeholders_match(sql, params)


def test_places_only_and_geoid_never_read_districts(monkeypatch):
    for kw in (dict(query="Springfield", jurisdiction_levels=None), dict(query=None, geoid="1772000",
               jurisdiction_levels=["special_district", "city"])):
        conn, _ = _run(monkeypatch, limit=2, **kw)
        sql, params = conn.calls[0]
        assert "FROM special_districts" not in sql
        assert _placeholders_match(sql, params)


def test_district_row_maps_function_county_and_website(monkeypatch):
    row = {
        "name": "Acorn Public Library District", "type": "special_district", "state_code": "IL",
        "state": "Illinois", "county": "Cook County", "geoid": None, "population": None, "latitude": None,
        "longitude": None, "website_url": "http://www.acornlibrary.org",
        "jurisdiction_id": "special_district_17417000100000", "district_function_code": "52",
        "district_function": "Libraries", "is_tracked": True, "tracked_rank": 0, "score": 1.0,
    }
    _, out = _run(monkeypatch, rows=[row], query=None, jurisdiction_levels=["special_district"], limit=1)
    r = out[0]
    assert r.subtitle == "Special District · Libraries"
    assert r.url == "http://www.acornlibrary.org"
    assert r.metadata["website"] == "http://www.acornlibrary.org"
    assert r.metadata["district_function_code"] == "52"
    assert r.metadata["is_tracked"] is True
    assert r.metadata["geoid"] is None


def test_function_list_endpoint(monkeypatch):
    rows = [{"code": "24", "name": "Local Fire Protection", "districts": 10, "tracked": 4}]
    conn = _Conn(rows)

    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(search_postgres, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(search.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/search/special-district-functions", params={"state": "co"})

    resp = asyncio.run(go())
    assert resp.status_code == 200
    assert resp.json() == {"state": "CO", "functions": rows}
    assert conn.calls[0][1] == ("CO",)
