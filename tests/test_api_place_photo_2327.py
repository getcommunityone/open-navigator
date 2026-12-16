"""GET /api/jurisdiction/{id}/photo serves a free, credited Commons photo or null (#2327).

The DB layer is mocked with a fake pool. The rows are synthetic and live only in this test.
"""

from __future__ import annotations

import asyncio
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import place_photo as route

JID = "tuscaloosa_0177256"


def _row(**over: Any) -> dict[str, Any]:
    base = {
        "place_photo_id": "pp_1",
        "jurisdiction_id": JID,
        "image_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Example.jpg/1600px-Example.jpg",
        "credit_author": "Example Author",
        "license": "CC BY-SA 4.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0",
        "commons_page_url": "https://commons.wikimedia.org/wiki/File:Example.jpg",
        "source_property": "P948",
    }
    base.update(over)
    return base


class _Conn:
    def __init__(self, row: dict | None | Exception):
        self.row = row
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetchrow(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if isinstance(self.row, Exception):
            raise self.row
        return self.row


class _Acquire:
    def __init__(self, conn: _Conn):
        self.conn = conn

    async def __aenter__(self) -> _Conn:
        return self.conn

    async def __aexit__(self, *_exc: object) -> None:
        return None


class _Pool:
    def __init__(self, conn: _Conn):
        self.conn = conn

    def acquire(self) -> _Acquire:
        return _Acquire(self.conn)


@pytest.fixture
def call(monkeypatch):
    def make(row: dict | None | Exception, jid: str = JID):
        conn = _Conn(row)

        async def fake_pool():
            return _Pool(conn)

        monkeypatch.setattr(route, "get_db_pool", fake_pool)
        app = FastAPI()
        app.include_router(route.router, prefix="/api")

        async def go() -> httpx.Response:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as c:
                return await c.get(f"/api/jurisdiction/{jid}/photo")

        return asyncio.run(go()), conn

    return make


def test_free_credited_photo_is_served(call) -> None:
    r, conn = call(_row())
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True
    assert body["photo"]["credit_author"] == "Example Author"
    assert body["photo"]["license"] == "CC BY-SA 4.0"
    assert body["photo"]["source_property"] == "P948"
    assert conn.calls[0][1] == (JID,)


def test_no_row_is_null_photo(call) -> None:
    r, _ = call(None)
    assert r.json() == {"jurisdiction_id": JID, "available": True, "photo": None}


def test_missing_mart_is_unavailable(call) -> None:
    r, _ = call(asyncpg.exceptions.UndefinedTableError("relation does not exist"))
    assert r.status_code == 200
    assert r.json() == {"jurisdiction_id": JID, "available": False, "photo": None}


def test_other_db_error_is_500(call) -> None:
    r, _ = call(RuntimeError("boom"))
    assert r.status_code == 500


@pytest.mark.parametrize(
    "bad",
    [
        {"license": "CC BY-NC-SA 4.0"},
        {"license": "CC BY-ND 2.0"},
        {"license": "Fair use"},
        {"license": None},
        {"license": ""},
        {"credit_author": "  "},
        {"image_url": "http://upload.wikimedia.org/x.jpg"},
        {"commons_page_url": None},
    ],
)
def test_unfree_or_uncredited_photo_is_not_served(call, bad) -> None:
    r, _ = call(_row(**bad))
    assert r.status_code == 200
    assert r.json()["photo"] is None


@pytest.mark.parametrize(
    "name",
    [
        "Public domain",
        "PD-US",
        "CC0",
        "CC0 1.0",
        "CC BY 4.0",
        "CC BY-SA 3.0",
        "cc-by-sa 2.5 de",
        "CC BY 2.0",
    ],
)
def test_free_license_names(name) -> None:
    assert route.is_free_license(name)


@pytest.mark.parametrize(
    "name", ["CC BY-NC 4.0", "CC BY-NC-ND 3.0", "GFDL", "All rights reserved", None, ""]
)
def test_unfree_license_names(name) -> None:
    assert not route.is_free_license(name)


def test_bad_id_is_400_with_no_query(call) -> None:
    r, conn = call(_row(), jid="bad id;drop")
    assert r.status_code == 400
    assert conn.calls == []


def test_route_is_mounted_in_the_app() -> None:
    from api.main import app

    assert (
        app.url_path_for("get_place_photo", jurisdiction_id=JID)
        == f"/api/jurisdiction/{JID}/photo"
    )
