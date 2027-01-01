"""/api/me/neighborhood (#4216): follow a Census block group, never an address. No network, no warehouse.

The area, the point and the reader below are made-up test stand-ins.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI
from loguru import logger

from api.auth import get_current_user
from api.routes import my_neighborhood as mn
from api.routes import near_home as nh

GEOID = "990010001001"
AREA = {
    "latitude": 33.1, "longitude": -87.6, "area_sq_miles": 0.4,
    "gov_id": "testville_9900100", "gov_name": "Testville", "gov_type": "city", "gov_geoid": "9900100", "gov_state": "ZZ",
    "county_id": "test_99001", "county_name": "Test County", "county_type": "county", "county_geoid": "99001",
    "county_state": "ZZ",
}


class Conn:
    def __init__(self, saved: str | None = None, area: dict | None = AREA, broken: bool = False) -> None:
        self.saved, self.area, self.broken, self.near_args = saved, area, broken, []

    async def fetchval(self, sql: str, *args: Any) -> Any:
        if self.broken:
            raise asyncpg.PostgresError(f"bad value {GEOID}")
        if "census_block_group" in sql:
            return 1 if self.area and args == (GEOID,) else None
        return self.saved

    async def fetchrow(self, _sql: str, *_args: Any) -> dict | None:
        return self.area

    async def execute(self, sql: str, *args: Any) -> None:
        self.saved = args[1] if sql.startswith("INSERT") else None

    async def fetch(self, _sql: str, *args: Any) -> list[dict]:
        self.near_args.append(args)
        return []


def call(monkeypatch, conn: Conn, method: str, path: str = "", signed_in: bool = True, **kw: Any) -> httpx.Response:
    class Pool:
        @asynccontextmanager
        async def acquire(self):
            yield conn

    async def pool():
        return Pool()

    async def no_officials():
        return None

    monkeypatch.setattr(mn, "get_db_pool", pool)
    monkeypatch.setattr(nh, "get_db_pool", pool)
    monkeypatch.setattr(nh, "ensure_officials", no_officials)
    app = FastAPI()
    app.include_router(mn.router, prefix="/api")
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(user_id=7) if signed_in else None

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.request(method, f"/api/me/neighborhood{path}", **kw)

    return asyncio.run(go())


def test_follow_then_see_it_then_stop(monkeypatch) -> None:
    conn = Conn()
    saved = call(monkeypatch, conn, "PUT", json={"block_group_geoid": GEOID})
    assert saved.status_code == 200 and saved.json()["following"] and conn.saved == GEOID
    seen = call(monkeypatch, conn, "GET")
    near = seen.json()["near"]
    assert seen.headers["cache-control"] == "no-store"
    assert near["scope"] == "neighborhood" and near["radius_miles"] == 1.0
    assert near["governing"]["name"] == "Testville" and near["county"]["name"] == "Test County"
    assert "middle of your neighborhood" in near["left_out"]
    assert len(conn.near_args) == 6 and all(a[:2] == (33.1, -87.6) and a[-1] == 1.0 for a in conn.near_args)
    gone = call(monkeypatch, conn, "POST", "/stop")
    assert gone.json() == {"following": False, "block_group_geoid": None, "near": None} and conn.saved is None
    assert call(monkeypatch, conn, "GET").json()["following"] is False


@pytest.mark.parametrize("method,path", [("GET", ""), ("PUT", ""), ("POST", "/stop")])
def test_signing_in_is_required(monkeypatch, method: str, path: str) -> None:
    body = {"json": {"block_group_geoid": GEOID}} if method == "PUT" else {}
    assert call(monkeypatch, Conn(), method, path, signed_in=False, **body).status_code == 401


@pytest.mark.parametrize(
    "body",
    [{"block_group_geoid": "35401"}, {"block_group_geoid": "9900100010010"}, {"block_group_geoid": GEOID, "address": "1 Test St"}],
)
def test_nothing_finer_than_a_block_group_is_accepted(monkeypatch, body: dict) -> None:
    conn = Conn()
    assert call(monkeypatch, conn, "PUT", json=body).status_code == 422
    assert conn.saved is None


def test_an_area_we_do_not_hold_is_not_saved(monkeypatch) -> None:
    conn = Conn(area=None)
    assert call(monkeypatch, conn, "PUT", json={"block_group_geoid": GEOID}).status_code == 404
    assert conn.saved is None


def test_a_saved_area_missing_from_the_list_is_said_plainly(monkeypatch) -> None:
    body = call(monkeypatch, Conn(saved=GEOID, area=None), "GET").json()
    assert body["following"] is True and body["near"] is None


def test_an_outage_is_a_503_and_the_area_is_not_logged(monkeypatch) -> None:
    lines: list[str] = []
    sink = logger.add(lines.append, format="{message}")
    try:
        r = call(monkeypatch, Conn(broken=True), "GET")
    finally:
        logger.remove(sink)
    assert r.status_code == 503 and GEOID not in r.text
    assert lines and GEOID not in "".join(lines)


@pytest.mark.parametrize("area,miles", [(0.0, 1.0), (0.4, 1.0), (3.2, 1.1), (50.0, 4.0), (9000.0, 10.0)])
def test_the_search_grows_with_a_large_area(area: float, miles: float) -> None:
    assert mn.radius_miles(area) == miles


def test_kinds_query_param_limits_or_skips_collect_around_5947(monkeypatch) -> None:
    conn = Conn(saved=GEOID)
    r = call(monkeypatch, conn, "GET", "?kinds=decision")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    assert len(conn.near_args) == 1

    conn2 = Conn(saved=GEOID)
    r2 = call(monkeypatch, conn2, "GET", "?kinds=none")
    assert r2.status_code == 200 and r2.headers["cache-control"] == "no-store"
    assert conn2.near_args == [] and r2.json()["near"]["governing"]["name"] == "Testville"

    assert call(monkeypatch, Conn(saved=GEOID), "GET", "?kinds=secret").status_code == 422
    assert call(monkeypatch, Conn(saved=GEOID), "GET", "?kinds=").status_code == 422
