"""GET /api/topics/{topic}/local-groups (#2235): groups organizing against Flock cameras, from DeFlock's list."""
from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import topic_local_groups as tl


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


def _get(monkeypatch, conn: _Conn, path: str, params: dict | None = None) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(tl, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(tl.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(path, params=params)

    return asyncio.run(go())


def _g(**kw) -> dict[str, Any]:
    base = {
        "group_id": "g1", "name": "Example Group A", "area": "Exampleville", "state_code": "AL", "state": "Alabama",
        "country": "US", "website_url": "https://example.org/group-a", "link_kind": "website", "description": None,
        "fetched_at": datetime(2026, 12, 6, tzinfo=UTC), "city_match": False,
    }
    base.update(kw)
    return base


PATH = "/api/topics/license-plate-readers/local-groups"


def test_national_lists_all_with_credit_and_note(monkeypatch) -> None:
    conn = _Conn(rows=[_g(), _g(group_id="g2", name="Example Group D", state_code=None, state="Canada - Ontario",
                                country="Canada", area=None), _g(group_id="g3", name=None)])
    body = _get(monkeypatch, conn, PATH).json()
    assert body["available"] is True and body["scope"] == "national" and body["total"] == 2
    assert [g["name"] for g in body["groups"]] == ["Example Group A", "Example Group D"]
    assert body["groups"][1]["state_code"] is None and body["groups"][1]["state"] == "Canada - Ontario"
    assert body["source_name"] == "DeFlock" and body["source_url"] == "https://deflock.org/groups"
    assert "not affiliated with DeFlock" in body["note"]
    assert body["last_updated"].startswith("2026-12-06")
    assert conn.calls[0][1] == (None, None)


def test_state_scope(monkeypatch) -> None:
    conn = _Conn(rows=[_g()])
    body = _get(monkeypatch, conn, PATH, {"state": "al"}).json()
    assert body["scope"] == "state" and body["state_code"] == "AL" and body["state"] == "Alabama"
    assert conn.calls[0][1] == ("AL", None)


def test_city_scope_when_a_group_matches(monkeypatch) -> None:
    conn = _Conn(rows=[_g(), _g(group_id="g2", name="Example Group B", area="Birmingham", city_match=True)])
    body = _get(monkeypatch, conn, PATH, {"state": "AL", "city": "Birmingham"}).json()
    assert body["scope"] == "city" and body["city"] == "Birmingham" and body["total"] == 1
    assert body["groups"][0]["name"] == "Example Group B"
    assert conn.calls[0][1] == ("AL", "Birmingham")


def test_city_falls_back_to_state(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn(rows=[_g()]), PATH, {"state": "AL", "city": "Mobile"}).json()
    assert body["scope"] == "state" and body["total"] == 1 and body["city"] == "Mobile"


def test_city_without_state_is_ignored(monkeypatch) -> None:
    conn = _Conn(rows=[_g()])
    body = _get(monkeypatch, conn, PATH, {"city": "Mobile"}).json()
    assert body["scope"] == "national" and body["city"] is None
    assert conn.calls[0][1] == (None, None)


def test_other_topic_and_unpublished_are_unavailable(monkeypatch) -> None:
    conn = _Conn(rows=[_g()])
    body = _get(monkeypatch, conn, "/api/topics/data-centers/local-groups").json()
    assert body["available"] is False and body["groups"] == [] and conn.calls == []
    r = _get(monkeypatch, _Conn(missing=True), PATH)
    assert r.status_code == 200 and r.json()["available"] is False
    assert _get(monkeypatch, _Conn(), PATH, {"state": "Alabama"}).status_code == 400
