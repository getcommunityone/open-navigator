"""GET /api/reels/{reel_id} (#5998): one clip, for an address that names it. The rows are test stand-ins."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api import privacy_redaction
from api.routes import reels
from tests.test_api_reels_5432 import SAFE, _row

HOME = "4127 Elmwood Road"


class _Conn:
    def __init__(self, row: dict[str, Any] | None, fail: bool = False) -> None:
        self.row, self.fail, self.calls = row, fail, []

    async def fetch(self, sql: str, *params: Any) -> list[Any]:
        return [self.row] if self.row else []

    async def fetchval(self, sql: str, *params: Any) -> int:
        return 1

    async def fetchrow(self, sql: str, *params: Any) -> dict[str, Any] | None:
        self.calls.append((sql, params))
        if self.fail:
            raise RuntimeError("down")
        return self.row

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_: Any):
        return None

    def acquire(self):
        return self


@pytest.fixture(autouse=True)
def _no_officials_load(monkeypatch):
    async def loaded():
        return None

    monkeypatch.setattr(privacy_redaction, "ensure_officials", loaded)


def _get(monkeypatch, conn: _Conn, path: str) -> httpx.Response:
    async def pool():
        return conn

    monkeypatch.setattr(reels, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(reels.router, prefix="/api")
    app.include_router(reels.clip_router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(path)

    return asyncio.run(go())


def test_one_clip_is_the_same_as_in_the_list(monkeypatch) -> None:
    row = _row("far", decision_statement="The council approved sidewalk repairs.", primary_theme="Parks")
    conn = _Conn(row)
    r = _get(monkeypatch, conn, "/api/reels/far")
    assert r.status_code == 200
    assert r.json() == _get(monkeypatch, _Conn(row), "/api/reels").json()["items"][0]
    [(sql, params)] = conn.calls
    assert "FROM reel c" in sql and SAFE in sql and params == ("far",)


@pytest.mark.parametrize("row", [None, _row("bad", headline="Watch free porn videos")])
def test_a_clip_we_do_not_serve_is_404(monkeypatch, row) -> None:
    assert _get(monkeypatch, _Conn(row), "/api/reels/gone").status_code == 404


def test_its_words_pass_the_privacy_filter(monkeypatch) -> None:
    row = _row("d1", headline="Patio plan at 4127 Elmwood deferred", decision_statement=f"The permit for the house at {HOME} was deferred.")
    r = _get(monkeypatch, _Conn(row), "/api/reels/d1")
    assert r.status_code == 200 and "4127" not in r.text and "decision_statement" not in r.json()


def test_a_failed_query_is_unavailable_not_gone(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(None, fail=True), "/api/reels/d1").status_code == 503


@pytest.mark.parametrize("module", ["api.main", "api.app"])
def test_the_other_reels_addresses_are_not_read_as_a_clips_id(module) -> None:
    """``/api/reels/overview`` has the same shape, so its route has to come first in both apps."""
    source = (Path(reels.__file__).parents[1] / f"{module.split('.')[1]}.py").read_text("utf-8")
    last = source.index("app.include_router(reels_routes.clip_router")
    assert all(source.index(f"app.include_router({r}.router") < last for r in ("reels_routes", "reels_near_routes", "reel_map_routes"))
