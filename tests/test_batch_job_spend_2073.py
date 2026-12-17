"""GET /api/batch-jobs/spend (#2073): no DB; the connection is faked."""
from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime

import httpx
import psycopg2.errors
import pytest
from fastapi import FastAPI

from api.auth import User, require_admin
from api.routes import batch_jobs


def _get(app, url, **kw):
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(url, **kw)

    return asyncio.run(go())


class _Cur:
    def __init__(self, script, missing=()):
        self.script, self.missing, self._next = script, missing, None

    def execute(self, sql, params=None):
        for table in self.missing:
            if table in sql:
                raise psycopg2.errors.UndefinedTable(table)
        if "bronze_llm_call" in sql:
            self._next = [(self.script["as_of"],)]
        elif "GROUP BY" in sql:
            self._next = self.script["rows"]
        else:
            self._next = [self.script["totals"][params[0]]]

    def fetchone(self):
        return self._next[0]

    def fetchall(self):
        return self._next


class _Conn:
    def __init__(self, script, missing=()):
        self.script, self.missing = script, missing

    def cursor(self):
        return _Cur(self.script, self.missing)

    def rollback(self):
        pass

    def close(self):
        pass


@pytest.fixture
def app():
    application = FastAPI()
    application.include_router(batch_jobs.router, prefix="/api")
    application.dependency_overrides[require_admin] = lambda: User(user_id=1, email="a@t.com", is_admin=True)
    return application


def _patch(monkeypatch, conn):
    monkeypatch.setattr("api.batch_jobs.batch_job_db.get_db_connection", lambda: conn)


def test_spend_returns_totals_rows_and_nulls(app, monkeypatch):
    script = {
        "as_of": datetime(2026, 12, 5, 12, 0, tzinfo=UTC),
        # (billed, calls, unpriced, failed, credit, paid, unrecorded)
        "totals": {
            1: (None, 3, 3, 0, None, None, None),
            7: (1.5, 12, 2, 1, 1.0, None, 0.5),
            30: (4.25, 45, 5, 4, 1.0, 2.0, 1.25),
        },
        "rows": [
            (date(2026, 12, 5), "analyze", "gemini-x", "batch", "credit", 10, 1.5, 0, 0),
            (date(2026, 12, 5), "screen", "mystery", "interactive", None, 2, None, 1, 1),
            (date(2026, 12, 5), "audio", "gemini-y", "interactive", "free_tier", 4, 0, 0, 0),
        ],
    }
    _patch(monkeypatch, _Conn(script))
    r = _get(app, "/api/batch-jobs/spend", params={"days": 7})
    assert r.status_code == 200
    b = r.json()
    assert b["as_of"] == "2026-12-05T12:00:00+00:00"
    none = {"credit_usd": 0, "paid_usd": 0, "unrecorded_usd": 0}
    assert b["totals"]["today"] == {
        "cost_usd": None, "call_count": 3, "unpriced_call_count": 3, "failed_call_count": 0, "split": none}
    assert b["totals"]["last_7d"]["split"] == {"credit_usd": 1.0, "paid_usd": 0, "unrecorded_usd": 0.5}
    assert b["totals"]["last_30d"]["failed_call_count"] == 4
    assert b["totals"]["last_7d"]["cost_usd"] == 1.5
    assert b["totals"]["last_30d"]["unpriced_call_count"] == 5
    assert b["rows"][0]["usage_date"] == "2026-12-05"
    assert b["rows"][1]["cost_usd"] is None and b["rows"][1]["unpriced_call_count"] == 1
    assert b["rows"][1]["failed_call_count"] == 1
    # Not recorded stays null, and a free-tier call costs 0, not "unknown" (#4088).
    assert [row["paid_with"] for row in b["rows"]] == ["credit", None, "free_tier"]
    assert b["rows"][2]["cost_usd"] == 0


def test_spend_missing_table_is_empty_not_500(app, monkeypatch):
    _patch(monkeypatch, _Conn({"as_of": None}, missing=("llm_cost_daily", "bronze_llm_call")))
    r = _get(app, "/api/batch-jobs/spend")
    assert r.status_code == 200
    b = r.json()
    assert b["as_of"] is None and b["rows"] == []
    assert b["totals"]["last_30d"] == {
        "cost_usd": None, "call_count": 0, "unpriced_call_count": 0, "failed_call_count": 0,
        "split": {"credit_usd": 0, "paid_usd": 0, "unrecorded_usd": 0}}


def test_spend_requires_admin(monkeypatch):
    application = FastAPI()
    application.include_router(batch_jobs.router, prefix="/api")
    r = _get(application, "/api/batch-jobs/spend")
    assert r.status_code in (401, 403)


def test_spend_rejects_bad_days(app):
    assert _get(app, "/api/batch-jobs/spend", params={"days": 0}).status_code == 422
