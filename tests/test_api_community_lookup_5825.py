"""GET /api/lookup/community reads community_place (#5825). The database is a fake; the rows are made up for the test."""

from __future__ import annotations

import asyncio

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import zip_lookup as route

ROW = {"name": "Testburg", "state_code": "AL", "state": "Alabama", "jurisdiction_id": "sample_01", "government": "Sample County"}


class _Pool:
    def __init__(self, out):
        self.out, self.params = out, None

    def acquire(self):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    async def fetch(self, _sql, *params):
        self.params = params
        if isinstance(self.out, Exception):
            raise self.out
        return self.out


def _get(monkeypatch, out, q):
    pool = _Pool(out)

    async def fake():
        return pool

    monkeypatch.setattr(route, "get_db_pool", fake)
    app = FastAPI()
    app.include_router(route.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/lookup/community", params={"q": q})

    return asyncio.run(go()), pool


def test_a_community_names_the_government_its_people_live_under(monkeypatch):
    r, pool = _get(monkeypatch, [ROW], "testb")
    assert r.json() == {"available": True, "items": [ROW]}
    assert pool.params == ("testb", "", "", "", 5)


@pytest.mark.parametrize("q,params", [
    ("Buhl, AL", ("buhl", "al", "buhl", "AL", 5)),
    ("buhl alabama", ("buhlalabama", "", "buhl", "AL", 5)),
    ("St. Clair", ("saintclair", "", "", "", 5)),
])
def test_the_words_are_read_with_or_without_a_state(monkeypatch, q, params):
    assert _get(monkeypatch, [], q)[1].params == params


def test_not_built_yet_says_so_and_a_failure_is_an_error(monkeypatch):
    assert _get(monkeypatch, asyncpg.exceptions.UndefinedTableError("x"), "buhl")[0].json() == {"available": False, "items": []}
    assert _get(monkeypatch, RuntimeError("x"), "buhl")[0].status_code == 500


def test_punctuation_alone_asks_nothing(monkeypatch):
    r, pool = _get(monkeypatch, [ROW], "..")
    assert r.json()["items"] == [] and pool.params is None
