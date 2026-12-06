"""Search counts timeout, concurrency, unavailable keys, and error logging (#2124).

All DB legs are mocked so these run without a warehouse and verify:
- search_tasks and count_tasks run concurrently rather than sequentially;
- timed-out or failing count/search legs omit their key from type_totals
  (missing key = unavailable) instead of fabricating 0 or a capped fallback;
- failed legs log a non-blank error string even for bare TimeoutError();
- search_documents_pg (no query) sorts/limits in a CTE before reading content;
- search_grants_pg (state-scoped browse) fences the state filter in a CTE.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
from fastapi import FastAPI
from loguru import logger

from api.routes import search, search_postgres


def _get(params: dict[str, Any]) -> httpx.Response:
    app = FastAPI()
    app.include_router(search.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/search", params=params)

    return asyncio.run(go())


def test_format_exc_never_returns_blank_for_timeout():
    err = TimeoutError()
    assert str(err) == ""
    formatted = search._format_exc(err, timeout_s=10.0)
    assert "TimeoutError" in formatted
    assert "10.0s" in formatted
    assert search._format_exc(ValueError("bad input")) == "ValueError: bad input"
    assert search._format_exc(RuntimeError()) == "RuntimeError"


def test_search_and_count_tasks_run_concurrently(monkeypatch):
    """search_tasks and count_tasks must overlap, not run back-to-back."""
    search_started = asyncio.Event()
    count_started = asyncio.Event()

    async def barrier_search(*a, **k):
        search_started.set()
        # Only succeeds if count_tasks starts BEFORE search_tasks finishes.
        await asyncio.wait_for(count_started.wait(), timeout=1.0)
        return []

    async def barrier_count(*a, **k):
        count_started.set()
        await asyncio.wait_for(search_started.wait(), timeout=1.0)
        return 42

    monkeypatch.setattr(search_postgres, "search_bills_pg", barrier_search)
    monkeypatch.setattr(search, "count_bills", barrier_count)
    monkeypatch.setattr(search, "SUBSEARCH_TIMEOUT_S", 2.0)

    res = _get({"types": "bills", "state": "AL", "limit": 1})
    assert res.status_code == 200
    assert res.json()["type_totals"]["bills"] == 42


def test_timed_out_count_leg_omits_key_and_logs_real_error(monkeypatch):
    """A timed-out count omits its key from type_totals and logs a real error (not blank)."""
    logs: list[str] = []
    sink_id = logger.add(lambda msg: logs.append(str(msg)), level="ERROR")
    try:
        async def fast_bills_search(*a, **k):
            return []

        async def fast_bills_count(*a, **k):
            return 17

        async def fast_docs_search(*a, **k):
            return []

        async def hang_docs_count(*a, **k):
            await asyncio.sleep(5)
            return 99

        monkeypatch.setattr(search_postgres, "search_bills_pg", fast_bills_search)
        monkeypatch.setattr(search, "count_bills", fast_bills_count)
        monkeypatch.setattr(search_postgres, "search_documents_pg", fast_docs_search)
        monkeypatch.setattr(search, "count_documents", hang_docs_count)
        monkeypatch.setattr(search, "SUBSEARCH_TIMEOUT_S", 0.05)

        res = _get({"types": "bills,documents", "state": "AL", "limit": 1})
        assert res.status_code == 200
        tt = res.json()["type_totals"]
        assert tt["bills"] == 17
        assert "documents" not in tt
        count_err_logs = [m for m in logs if "documents count failed:" in m]
        assert count_err_logs, f"expected error log for documents count, got: {logs}"
        assert "TimeoutError" in count_err_logs[0]
        assert not count_err_logs[0].rstrip().endswith("failed:")
    finally:
        logger.remove(sink_id)


def test_timed_out_search_without_count_omits_key_and_logs_real_error(monkeypatch):
    """A timed-out search leg with no count helper omits its key instead of returning 0."""
    logs: list[str] = []
    sink_id = logger.add(lambda msg: logs.append(str(msg)), level="ERROR")
    try:
        async def hang_jurisdictions(*a, **k):
            await asyncio.sleep(5)
            return []

        monkeypatch.setattr(search_postgres, "search_jurisdictions_pg", hang_jurisdictions)
        monkeypatch.setattr(search, "SUBSEARCH_TIMEOUT_S", 0.05)

        res = _get({"types": "jurisdictions", "state": "AL", "limit": 1})
        assert res.status_code == 200
        assert "jurisdictions" not in res.json()["type_totals"]
        err_logs = [m for m in logs if "jurisdictions search failed:" in m]
        assert err_logs and "TimeoutError" in err_logs[0]
    finally:
        logger.remove(sink_id)


def test_org_facets_skips_duplicate_count_organizations_and_omits_on_limit1_timeout(monkeypatch):
    """When facets=org_type is requested, count_organizations is not redundantly run."""
    org_count_calls = {"n": 0}

    async def fake_org_search(*a, **k):
        return []

    async def fake_org_count(**k):
        org_count_calls["n"] += 1
        return 123

    async def fake_org_facets(**k):
        return None  # simulated timeout

    monkeypatch.setattr(search_postgres, "search_organizations_pg", fake_org_search)
    monkeypatch.setattr(search, "count_organizations", fake_org_count)
    monkeypatch.setattr(search, "count_organization_types", fake_org_facets)

    res = _get({"types": "organizations", "facets": "org_type", "state": "AL", "limit": 1})
    assert res.status_code == 200
    body = res.json()
    assert org_count_calls["n"] == 0
    assert "org_type_totals" not in body
    assert "organizations" not in body["type_totals"]


class _RecordingConn:
    def __init__(self):
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    class _Tx:
        async def __aenter__(self):
            return None

        async def __aexit__(self, *_):
            return None

    def transaction(self):
        return self._Tx()

    async def execute(self, sql: str, *params: Any):
        self.calls.append((sql, params))

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return []


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    class _Acq:
        def __init__(self, conn):
            self.conn = conn

        async def __aenter__(self):
            return self.conn

        async def __aexit__(self, *_):
            return None

    def acquire(self):
        return self._Acq(self.conn)


def test_search_documents_browse_defers_content_detoast_to_outer_select(monkeypatch):
    conn = _RecordingConn()

    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(search_postgres, "get_db_pool", pool)
    asyncio.run(search_postgres.search_documents_pg(None, state="AL", limit=25))
    sql = conn.calls[0][0]
    assert "WITH top_docs AS" in sql
    assert "JOIN event_documents d USING (event_document_id)" in sql
    assert "ORDER BY t.event_date DESC NULLS LAST, t.event_document_id DESC" in sql


def test_search_grants_state_browse_fences_state_filter(monkeypatch):
    conn = _RecordingConn()

    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(search_postgres, "get_db_pool", pool)
    asyncio.run(search_postgres.search_grants_pg(None, state="AL", limit=20))
    sql = conn.calls[0][0]
    assert "WITH scoped AS MATERIALIZED" in sql
    assert "grantor_state_code = $1" in sql
