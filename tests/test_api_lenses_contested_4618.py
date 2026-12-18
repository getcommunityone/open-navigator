"""GET /api/lenses (#4618): Disputed decisions lens and contested_count share _CONTESTED_WHERE with decision_browse."""

from __future__ import annotations

import asyncio
import datetime as dt
import re
import sqlite3
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api.routes import decision_browse, lenses


class _Conn:
    def __init__(self) -> None:
        self.calls: list[str] = []

    async def fetch(self, sql: str, *params: Any) -> list[dict[str, Any]]:
        self.calls.append(sql)
        return []

    async def fetchrow(self, sql: str, *params: Any) -> dict[str, Any]:
        self.calls.append(sql)
        return {
            "contested_count": 0,
            "tracked_spending": 0,
            "total_decisions": 0,
            "coming_back_count": 0,
        }

    async def fetchval(self, sql: str, *params: Any) -> Any:
        self.calls.append(sql)
        return None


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

        async def passthrough(resp: Any, _fields: Any) -> Any:
            return resp

        monkeypatch.setattr(lenses, "get_db_pool", pool)
        monkeypatch.setattr(lenses, "redact_response", passthrough)
        app = FastAPI()
        app.include_router(lenses.router)

        async def go() -> httpx.Response:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.get("/api/lenses", params=params)

        return asyncio.run(go()), conn

    return _run


def _lens_and_activity_sql(conn: _Conn) -> tuple[str, str]:
    contested_sql = next(s for s in conn.calls if "ORDER BY conflict DESC" in s)
    activity_sql = next(s for s in conn.calls if "AS contested_count" in s)
    return contested_sql, activity_sql


def _to_sqlite(expr: str) -> str:
    return expr.replace("current_date - 730", "date('now', '-730 days')")


def _seed_sqlite() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.execute(
        """
        CREATE TABLE item_interestingness (
            event_decision_id TEXT PRIMARY KEY,
            occurred_at TEXT,
            total_votes INTEGER,
            votes_yes INTEGER,
            votes_no INTEGER,
            competing_views_count INTEGER,
            conflict REAL
        )
        """
    )
    recent = (dt.date.today() - dt.timedelta(days=30)).isoformat()
    rows = [
        # Excluded: 5-0 vote with competing views (conflict scores 0.3 upstream)
        ("unanimous_with_views", recent, 5, 5, 0, 2, 0.30),
        # Excluded: 4-0 vote with one abstention (total 5, conflict scores 0.14 upstream)
        ("four_zero_abstention", recent, 5, 4, 0, 0, 0.14),
        # Excluded: 2023 split vote (outside past two years)
        ("old_2023_split", "2023-06-15", 5, 3, 2, 2, 0.86),
        # Excluded: no vote, only 1 competing view
        ("no_vote_one_view", recent, 0, None, None, 1, 0.60),
        # Excluded: no vote, NULL competing views
        ("no_vote_null_views", recent, 0, None, None, None, 0.00),
        # Included: recent split vote (3-2)
        ("split_recent", recent, 5, 3, 2, 0, 0.56),
        # Included: recent no-vote (total_votes = 0) with 2 differing views
        ("no_vote_two_views", recent, 0, None, None, 2, 0.70),
        # Included: recent no-vote (total_votes IS NULL) with 2 differing views
        ("null_vote_two_views", recent, None, None, None, 2, 0.70),
    ]
    db.executemany("INSERT INTO item_interestingness VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
    return db


def test_lenses_and_decision_browse_share_one_contested_rule() -> None:
    assert lenses.contested_where("ii") == decision_browse._CONTESTED_WHERE
    assert lenses._CONTESTED_WHERE == lenses.contested_where()


@pytest.mark.parametrize("window", ["all", "fiveyear", "year"])
def test_contested_lens_and_count_use_shared_rule_and_keep_contract(run, window: str) -> None:
    resp, conn = run({"window": window})
    assert resp.status_code == 200
    body = resp.json()

    contested_lens = next(item for item in body["lenses"] if item["id"] == "contested")
    assert contested_lens["label"] == "Disputed decisions"
    contested_activity = next(item for item in body["activity"] if item["query"] == "contested")
    assert contested_activity["label"] == "disputed decisions"

    contested_sql, activity_sql = _lens_and_activity_sql(conn)
    assert "conflict > 0" not in contested_sql
    assert "conflict > 0" not in activity_sql
    assert lenses._CONTESTED_WHERE in contested_sql
    assert f"FILTER (WHERE {lenses._CONTESTED_WHERE}) AS contested_count" in activity_sql
    assert "occurred_at >= current_date - 730" in contested_sql
    assert "occurred_at >= current_date - 730" in activity_sql

    # Other lenses keep their own rules without the 730-day disputed cap.
    money_sql = next(s for s in conn.calls if "ORDER BY money DESC" in s)
    assert "current_date - 730" not in money_sql


def test_unanimous_abstention_and_2023_decisions_are_excluded_from_lens_and_count(run) -> None:
    resp, conn = run({"window": "all"})
    assert resp.status_code == 200
    contested_sql, activity_sql = _lens_and_activity_sql(conn)

    lens_match = re.search(r"FROM\s+item_interestingness\s+WHERE\s+(.*?)\s+ORDER BY\b", contested_sql, re.S)
    assert lens_match is not None
    lens_where = lens_match.group(1)

    count_match = re.search(r"COUNT\(\*\)\s+FILTER\s+\(WHERE\s+(.*?)\)\s+AS\s+contested_count", activity_sql, re.S)
    assert count_match is not None
    count_where = count_match.group(1)

    expected = {"split_recent", "no_vote_two_views", "null_vote_two_views"}
    excluded = {"unanimous_with_views", "four_zero_abstention", "old_2023_split"}

    db = _seed_sqlite()
    try:
        lens_ids = {
            row[0]
            for row in db.execute(
                f"SELECT event_decision_id FROM item_interestingness WHERE {_to_sqlite(lens_where)}"
            )
        }
        assert lens_ids == expected
        assert lens_ids.isdisjoint(excluded)

        (contested_count,) = db.execute(
            f"SELECT COUNT(*) FILTER (WHERE {_to_sqlite(count_where)}) FROM item_interestingness"
        ).fetchone()
        assert contested_count == len(expected)

        browse_ids = {
            row[0]
            for row in db.execute(
                f"SELECT ii.event_decision_id FROM item_interestingness ii "
                f"WHERE {_to_sqlite(decision_browse._CONTESTED_WHERE)}"
            )
        }
        assert browse_ids == lens_ids
    finally:
        db.close()
