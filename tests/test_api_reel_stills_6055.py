"""GET /api/reels/stills/{reel_id}.jpg (#6055): the picture, or a plain 404. Every row here is a test stand-in."""

from __future__ import annotations

import asyncpg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.routes import reels

JPEG = b"\xff\xd8test\xff\xd9"


class _Conn:
    def __init__(self, answer) -> None:
        self.answer, self.asked = answer, []

    async def fetchval(self, sql: str, *params):
        self.asked.append((sql, params))
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    def acquire(self):
        return self


def _get(monkeypatch: pytest.MonkeyPatch, conn: _Conn, name: str = "topic-abc.jpg"):
    async def pool() -> _Conn:
        return conn

    monkeypatch.setattr(reels, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(reels.router, prefix="/api")
    return TestClient(app).get(f"/api/reels/stills/{name}")


def test_the_picture_is_served_as_a_jpeg_a_browser_may_keep(monkeypatch) -> None:
    conn = _Conn(JPEG)
    r = _get(monkeypatch, conn)
    assert r.status_code == 200 and r.content == JPEG and r.headers["content-type"] == "image/jpeg"
    assert "max-age=86400" in r.headers["cache-control"]
    sql, params = conn.asked[0]
    assert params == ("topic-abc",) and "public.reel_still" in sql and "bronze" not in sql


@pytest.mark.parametrize("answer", [None, asyncpg.UndefinedTableError("no table")])
def test_no_picture_or_no_table_yet_is_not_found(monkeypatch, answer) -> None:
    assert _get(monkeypatch, _Conn(answer)).status_code == 404


def test_an_id_that_cant_be_ours_never_reaches_the_database(monkeypatch) -> None:
    conn = _Conn(JPEG)
    assert _get(monkeypatch, conn, "a%20b;--.jpg").status_code == 422 and conn.asked == []
