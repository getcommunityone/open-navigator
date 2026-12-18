"""GET /api/decisions?sort=contested (#4567): "disputed" is a rule, not only an order.

A disputed decision is from the past two years and has a split vote (yes and no both recorded), or, with no vote on
record, at least two differing views raised. The rule sits in both the count and the list query, so the total and the
cards agree. The DB layer is stubbed: it records SQL and returns no rows.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api.routes import decision_browse

SPLIT_VOTE = "COALESCE(ii.votes_yes, 0) > 0 AND COALESCE(ii.votes_no, 0) > 0"
NO_VOTE_VIEWS = "COALESCE(ii.total_votes, 0) = 0 AND ii.competing_views_count >= 2"
TWO_YEARS = "ii.occurred_at >= current_date - 730"


class _Conn:
    def __init__(self) -> None:
        self.calls: list[str] = []

    async def fetchval(self, sql: str, *params: Any):
        self.calls.append(sql)
        return 0

    async def fetch(self, sql: str, *params: Any):
        self.calls.append(sql)
        return []


class _Acquire:
    def __init__(self, conn: _Conn) -> None:
        self.conn = conn

    async def __aenter__(self) -> _Conn:
        return self.conn

    async def __aexit__(self, *_: object) -> None:
        return None


class _Pool:
    def __init__(self, conn: _Conn) -> None:
        self.conn = conn

    def acquire(self) -> _Acquire:
        return _Acquire(self.conn)


@pytest.fixture
def run(monkeypatch):
    def _run(params: dict[str, Any]) -> tuple[httpx.Response, _Conn]:
        conn = _Conn()

        async def pool() -> _Pool:
            return _Pool(conn)

        async def no_type(_conn: Any) -> bool:
            return False

        async def passthrough(resp: Any, _fields: Any) -> Any:
            return resp

        monkeypatch.setattr(decision_browse, "get_db_pool", pool)
        monkeypatch.setattr(decision_browse, "meeting_type_available", no_type)
        monkeypatch.setattr(decision_browse, "redact_response", passthrough)
        app = FastAPI()
        app.include_router(decision_browse.router)

        async def go() -> httpx.Response:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.get("/decisions", params=params)

        return asyncio.run(go()), conn

    return _run


def _count_and_list(conn: _Conn) -> tuple[str, str]:
    count_sql = next(s for s in conn.calls if s.startswith("SELECT COUNT(*)"))
    list_sql = next(s for s in conn.calls if "ORDER BY" in s)
    return count_sql, list_sql


def test_contested_keeps_only_disputed_decisions_in_count_and_list(run) -> None:
    resp, conn = run({"sort": "contested", "state": "AL"})
    assert resp.status_code == 200
    count_sql, list_sql = _count_and_list(conn)
    for sql in (count_sql, list_sql):
        assert TWO_YEARS in sql
        assert SPLIT_VOTE in sql
        assert NO_VOTE_VIEWS in sql


def test_contested_is_the_default_sort(run) -> None:
    _, conn = run({})
    count_sql, _ = _count_and_list(conn)
    assert TWO_YEARS in count_sql


def test_contested_orders_the_closest_split_first(run) -> None:
    _, conn = run({"sort": "contested"})
    _, list_sql = _count_and_list(conn)
    order = list_sql[list_sql.index("ORDER BY"):]
    assert order.index("abs(COALESCE(ii.votes_yes, 0) - COALESCE(ii.votes_no, 0))") < order.index(
        "ii.competing_views_count DESC"
    )


@pytest.mark.parametrize("sort", ["recent", "interesting"])
def test_other_sorts_list_every_decision(run, sort: str) -> None:
    _, conn = run({"sort": sort})
    count_sql, list_sql = _count_and_list(conn)
    for sql in (count_sql, list_sql):
        assert TWO_YEARS not in sql
        assert SPLIT_VOTE not in sql
