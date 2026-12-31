"""POST /api/reels/near (#5841): each level's own count, no filling from further out, and no area in a log or a trace.

Every row and code here is a test stand-in.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from loguru import logger

from api import privacy_redaction
from api.routes import reels, reels_near
from tests.test_api_reels_5432 import _row

BLOCK = "011250101001002"
PLACE = "testville_0100000"
ZIP = "35499"


class _Conn:
    """Answers by level. ``totals`` is keyed as the API's levels are."""

    def __init__(self, totals: dict[str, int], fail: str | None = None) -> None:
        self.totals, self.fail, self.fetched = totals, fail, []

    def _level(self, params: tuple[Any, ...]) -> str:
        return "place" if params[0] == PLACE else params[0]

    async def fetchval(self, sql: str, *params: Any) -> Any:
        if self.fail:
            raise RuntimeError(f"could not read {self.fail}")
        if "census_tract_zip" in sql:
            assert params == (BLOCK[:11],)
            return ZIP
        return self.totals.get(self._level(params), 0)

    async def fetch(self, sql: str, *params: Any) -> list[dict[str, Any]]:
        self.fetched.append((self._level(params), sql, params))
        return [_row()] if self.totals.get(self._level(params)) else []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    def acquire(self):
        return self


def _post(monkeypatch: pytest.MonkeyPatch, conn: _Conn, **body: Any):
    async def pool() -> _Conn:
        return conn

    async def loaded() -> None:
        return None

    monkeypatch.setattr(reels_near, "get_db_pool", pool)
    monkeypatch.setattr(privacy_redaction, "ensure_officials", loaded)
    app = FastAPI()
    app.include_router(reels_near.router, prefix="/api")
    return TestClient(app).post("/api/reels/near", json=body)


def test_the_narrowest_level_with_a_clip_shows_and_every_level_is_counted(monkeypatch) -> None:
    conn = _Conn({"tract": 3, "zip": 29, "place": 163})
    r = _post(monkeypatch, conn, block=BLOCK, place=PLACE)
    body = r.json()
    assert (body["level"], body["total"]) == ("tract", 3)
    assert body["levels"] == [
        {"level": "block", "total": 0}, {"level": "block_group", "total": 0}, {"level": "tract", "total": 3},
        {"level": "zip", "total": 29}, {"level": "place", "total": 163},
    ]  # fmt: skip
    assert r.headers["cache-control"] == "no-store"
    level, sql, params = conn.fetched[0]
    assert level == "tract" and params[:2] == ("tract", reels.area_key("tract", BLOCK[:11]))
    assert "reel_area" in sql and BLOCK[:11] not in sql


def test_a_level_asked_for_is_never_filled_from_further_out(monkeypatch) -> None:
    body = _post(monkeypatch, _Conn({"zip": 29}), block=BLOCK, level="block").json()
    assert (body["level"], body["total"], body["items"]) == ("block", 0, [])


def test_nothing_anywhere_is_no_level(monkeypatch) -> None:
    body = _post(monkeypatch, _Conn({}), block_group=BLOCK[:12]).json()
    assert body["level"] is None and [x["level"] for x in body["levels"]] == ["block_group", "tract", "zip"]


def test_the_answer_a_log_and_a_failure_never_hold_the_area(monkeypatch) -> None:
    lines: list[str] = []
    sink = logger.add(lambda m: lines.append(str(m)), level="DEBUG")
    try:
        ok = _post(monkeypatch, _Conn({"block": 1}), block=BLOCK, place=PLACE)
        failed = _post(monkeypatch, _Conn({}, fail=BLOCK), block=BLOCK)
    finally:
        logger.remove(sink)
    assert ok.status_code == 200 and failed.status_code == 503
    said = "".join(lines) + ok.text + failed.text
    assert "RuntimeError" in said
    assert BLOCK[:11] not in said and ZIP not in said


@pytest.mark.parametrize("body", [{}, {"block": "12"}, {"block": BLOCK, "tract": BLOCK[:11]}, {"zip": ZIP, "address": "1 Test St"}, {"zip": ZIP, "level": "county"}])
def test_other_bodies_are_refused(monkeypatch, body) -> None:
    assert _post(monkeypatch, _Conn({}), **body).status_code == 422


def test_the_key_is_the_one_dbt_makes() -> None:
    macro = (Path(__file__).parents[1] / "dbt_project/macros/reel_area_key.sql").read_text()
    assert re.search(r"md5\('\{\{ level \}\}:' \|\| \{\{ code \}\}\)", macro)
    assert reels.area_key("zip", "35401") == __import__("hashlib").md5(b"zip:35401").hexdigest()
