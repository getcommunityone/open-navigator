"""GET /api/money-and-talk/place (#4226): one government's budget beside its decisions, or "not available"."""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import httpx
from fastapi import FastAPI

from api.routes import money_and_talk as mt


class _Conn:
    def __init__(self, rows=None, error: Exception | None = None):
        self.rows, self.error, self.calls = rows or [], error, []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.error:
            raise self.error
        return self.rows


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        conn = self.conn

        class _Ctx:
            async def __aenter__(self):
                return conn

            async def __aexit__(self, *a):
                return False

        return _Ctx()


def _get(monkeypatch, conn: _Conn, params: dict) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(mt, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(mt.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/money-and-talk/place", params=params)

    return asyncio.run(go())


def _row(category: str, share: float, decisions: int, decision_share: float) -> dict[str, Any]:
    return {
        "budget_category": category, "fiscal_year": 2023, "budget_amount": 1000, "budget_share_pct": share,
        "decision_count": decisions, "decision_share_pct": decision_share, "total_decisions": 40,
        "first_month": date(2024, 6, 1), "last_month": date(2026, 12, 1),
    }


def test_a_place_with_both_gets_its_categories(monkeypatch):
    conn = _Conn([_row("Public Safety", 30.0, 4, 10.0), _row("Parks & Recreation", 8.0, 12, 30.0)])
    body = _get(monkeypatch, conn, {"jurisdiction_id": "testville_0100001"}).json()
    assert body["available"] is True and body["fiscal_year"] == "2023"
    assert (body["first_month"], body["last_month"], body["total_decisions"]) == ("2024-06", "2026-12", 40)
    assert [c["category"] for c in body["categories"]] == ["Public Safety", "Parks & Recreation"]
    assert conn.calls[0][1] == ("testville_0100001",)


def test_a_place_without_both_is_not_available(monkeypatch):
    body = _get(monkeypatch, _Conn([]), {"jurisdiction_id": "testville_0100001"}).json()
    assert body["available"] is False and body["categories"] == []


def test_a_failed_read_is_not_available_rather_than_an_error(monkeypatch):
    body = _get(monkeypatch, _Conn(error=RuntimeError("relation does not exist")), {"jurisdiction_id": "x_1"}).json()
    assert body["available"] is False


def test_a_bad_or_missing_id_is_rejected(monkeypatch):
    assert _get(monkeypatch, _Conn([]), {"jurisdiction_id": "x' OR 1=1"}).status_code == 422
    assert _get(monkeypatch, _Conn([]), {}).status_code == 422
    assert _get(monkeypatch, _Conn([]), {"jurisdiction_id": "  "}).status_code == 422
