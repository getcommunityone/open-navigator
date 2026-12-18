"""#4216: migration 134 and /api/me/neighborhood on Postgres: one area per reader, cleared when they stop.

Runs on a fresh database inside the throwaway cluster, with made-up readers, areas and governments.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit, urlunsplit

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.auth import get_current_user
from api.routes import my_neighborhood as mn
from api.routes import near_home as nh

pytestmark = pytest.mark.db

MIGRATIONS = Path(__file__).resolve().parents[2] / "packages/hosting/scripts/neon/migrations"
DB_NAME = "neighborhood_test"
BASE = """
CREATE TABLE "user" (user_id SERIAL PRIMARY KEY, username TEXT);
INSERT INTO "user" (username) VALUES ('test-user-1'), ('test-user-2');
CREATE TABLE jurisdictions (jurisdiction_id text, name text, jurisdiction_type text, geoid text, state_code text);
INSERT INTO jurisdictions VALUES ('testville_1', 'Testville', 'city', '9900100', 'ZZ');
CREATE TABLE census_block_group (geoid text PRIMARY KEY, latitude float8, longitude float8, area_sq_miles float8,
    jurisdiction_id text, county_jurisdiction_id text);
INSERT INTO census_block_group VALUES ('990010001001', 33.1, -87.6, 0.4, 'testville_1', NULL),
    ('990010001002', 33.2, -87.7, 50, NULL, NULL);
"""


def _migration() -> str:
    [found] = sorted(MIGRATIONS.glob("134_*.sql"))
    return found.read_text(encoding="utf-8")


def _dsn_for(dsn: str, db: str) -> str:
    return urlunsplit(urlsplit(dsn)._replace(path=f"/{db}"))


async def _run(dsn: str, *scripts: str) -> None:
    conn = await asyncpg.connect(dsn)
    try:
        for script in scripts:
            await conn.execute(script)
    finally:
        await conn.close()


def _rows(dsn: str, sql: str) -> list[tuple]:
    async def go():
        conn = await asyncpg.connect(dsn)
        try:
            return [tuple(r) for r in await conn.fetch(sql)]
        finally:
            await conn.close()

    return asyncio.run(go())


@pytest.fixture(scope="module")
def dsn(seeded_db: str) -> str:
    target = _dsn_for(seeded_db, DB_NAME)
    asyncio.run(_run(seeded_db, f"CREATE DATABASE {DB_NAME}"))
    asyncio.run(_run(target, BASE, _migration(), _migration()))  # twice: safe to run again
    return target


def _call(dsn: str, monkeypatch, method: str, path: str = "", user_id: int = 1, **kw) -> dict:
    async def no_officials():
        return None

    async def go():
        conn = await asyncpg.connect(dsn)

        class Pool:
            @asynccontextmanager
            async def acquire(self):
                yield conn

        async def pool():
            return Pool()

        monkeypatch.setattr(mn, "get_db_pool", pool)
        monkeypatch.setattr(nh, "get_db_pool", pool)
        monkeypatch.setattr(nh, "ensure_officials", no_officials)
        app = FastAPI()
        app.include_router(mn.router, prefix="/api")
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(user_id=user_id)
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                r = await c.request(method, f"/api/me/neighborhood{path}", **kw)
                assert r.status_code == 200, r.text
                return r.json()
        finally:
            await conn.close()

    return asyncio.run(go())


def test_follow_switch_and_stop(dsn: str, monkeypatch) -> None:
    for geoid in ("990010001001", "990010001002"):
        _call(dsn, monkeypatch, "PUT", json={"block_group_geoid": geoid})
    assert _rows(dsn, "SELECT user_id, block_group_geoid FROM user_neighborhood") == [(1, "990010001002")]
    near = _call(dsn, monkeypatch, "GET")["near"]
    assert near["radius_miles"] == 4.0 and near["governing"] is None
    # This database has none of the record tables: each kind is unavailable, never none.
    assert len(near["unavailable"]) == 6 and near["counts"] == {}
    assert _call(dsn, monkeypatch, "GET", user_id=2)["following"] is False
    _call(dsn, monkeypatch, "PUT", json={"block_group_geoid": "990010001001"})
    assert _call(dsn, monkeypatch, "GET")["near"]["governing"]["name"] == "Testville"
    assert _call(dsn, monkeypatch, "POST", "/stop")["following"] is False
    assert _rows(dsn, "SELECT block_group_geoid, followed_at FROM user_neighborhood") == [(None, None)]
    assert _call(dsn, monkeypatch, "GET")["following"] is False


def test_the_table_holds_only_a_whole_block_group_id(dsn: str) -> None:
    for value in ("'35401'", "'990010001001000'"):
        with pytest.raises(asyncpg.CheckViolationError):
            asyncio.run(_run(dsn, f"INSERT INTO user_neighborhood VALUES (2, {value}, now())"))
    columns = _rows(dsn, "SELECT column_name FROM information_schema.columns WHERE table_name = 'user_neighborhood' ORDER BY 1")
    assert columns == [("block_group_geoid",), ("followed_at",), ("user_id",)]


def test_deleting_the_account_removes_it(dsn: str) -> None:
    rule = _rows(dsn, "SELECT confdeltype::text FROM pg_constraint WHERE conname = 'fk_user_neighborhood_user'")
    assert rule == [("c",)]  # c = cascade
