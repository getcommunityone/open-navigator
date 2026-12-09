"""GET /api/search ?body_type= narrows only the meetings results and their count (#2822).

The DB layer is mocked: rows are test stand-ins, not warehouse figures.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api.routes import search, search_postgres


class _Row(dict):
    pass


class _Conn:
    def __init__(self, page_rows=None, body_rows=None, count=0):
        self.page_rows = [_Row(r) for r in (page_rows or [])]
        self.body_rows = [_Row(r) for r in (body_rows or [])]
        self.count = count
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql, *params):
        self.calls.append((sql, params))
        return self.body_rows if "FROM meeting_body_type WHERE video_id = ANY" in sql else self.page_rows

    async def fetchval(self, sql, *params):
        self.calls.append((sql, params))
        return self.count


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *_):
        return None


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


def _pool_for(monkeypatch, conn):
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(search_postgres, "get_db_pool", pool)


def _page_row(**kw):
    base = dict(
        is_analyzed=False, event_meeting_id=None, event_document_id=7, body_name="Planning Commission",
        jurisdiction_name="Tuscaloosa", jurisdiction_type="city", state_code="AL", state="Alabama",
        city="Tuscaloosa", iso_date="2026-06-02", video_id="abc123", video_url=None, leg="ed",
        snippet="agenda",
    )
    base.update(kw)
    return base


def _run(coro):
    return asyncio.run(coro)


def test_events_filter_is_exists_in_every_leg_and_results_carry_body(monkeypatch) -> None:
    conn = _Conn(
        page_rows=[_page_row(), _page_row(video_id="zzz", is_analyzed=True, event_meeting_id=5)],
        body_rows=[{"video_id": "abc123", "body_type": "planning_zoning", "body_type_label": "Planning and zoning"}],
    )
    _pool_for(monkeypatch, conn)
    results = _run(search_postgres.search_events_pg(state="AL", city="Tuscaloosa", body_type="planning_zoning"))
    main_sql, main_params = conn.calls[0]
    assert "planning_zoning" in main_params
    # analysed (em), unanalysed (ed) legs filtered by EXISTS on the view
    assert "bt.video_id = em.video_id" in main_sql
    assert "bt.video_id = ed.video_id" in main_sql
    by_video = {r.metadata["video_id"]: r.metadata for r in results}
    assert by_video["abc123"]["body_type"] == "planning_zoning"
    assert by_video["abc123"]["body_type_label"] == "Planning and zoning"
    assert by_video["zzz"]["body_type"] is None  # no row -> null, still listed


def test_events_passage_leg_is_filtered_too(monkeypatch) -> None:
    conn = _Conn(page_rows=[])
    _pool_for(monkeypatch, conn)
    _run(search_postgres.search_events_pg(query="data center", body_type="school_board"))
    assert "bt.video_id = dm.video_id" in conn.calls[0][0]


def test_events_without_body_type_has_no_join_in_main_query(monkeypatch) -> None:
    conn = _Conn(page_rows=[_page_row()])
    _pool_for(monkeypatch, conn)
    results = _run(search_postgres.search_events_pg(state="AL"))
    assert "meeting_body_type" not in conn.calls[0][0]
    assert results[0].metadata["body_type"] is None


def test_body_lookup_failure_does_not_break_results(monkeypatch) -> None:
    class _Boom(_Conn):
        async def fetch(self, sql, *params):
            if "FROM meeting_body_type WHERE video_id = ANY" in sql:
                raise RuntimeError("relation does not exist")
            return await super().fetch(sql, *params)

    _pool_for(monkeypatch, _Boom(page_rows=[_page_row()]))
    results = _run(search_postgres.search_events_pg(state="AL"))
    assert len(results) == 1 and results[0].metadata["body_type"] is None


def test_count_events_uses_same_filter_and_cache_key_includes_body(monkeypatch) -> None:
    search._count_cache.clear()
    search._count_cache_ttl.clear()
    conn = _Conn(count=4)
    _pool_for(monkeypatch, conn)
    filtered = _run(search.count_events(state="AL", city="Tuscaloosa", body_type="council"))
    unfiltered_conn = _Conn(count=90)
    _pool_for(monkeypatch, unfiltered_conn)
    unfiltered = _run(search.count_events(state="AL", city="Tuscaloosa"))
    assert (filtered, unfiltered) == (4, 90)  # not served from each other's cache
    sql, params = conn.calls[0]
    assert "council" in params
    assert "bt.video_id = em.video_id" in sql and "bt.video_id = ed.video_id" in sql
    assert "meeting_body_type" not in unfiltered_conn.calls[0][0]


def test_count_events_passage_leg_filtered(monkeypatch) -> None:
    search._count_cache.clear()
    search._count_cache_ttl.clear()
    conn = _Conn(count=1)
    _pool_for(monkeypatch, conn)
    _run(search.count_events(query="fluoride", state="AL", body_type="board_of_health"))
    assert "bt.video_id = dm.video_id" in conn.calls[0][0]


@pytest.fixture
def get(monkeypatch):
    def _get(params: dict[str, Any], seen: dict[str, Any]) -> httpx.Response:
        async def fake_events(*a, **kw):
            seen["events"] = kw
            return []

        async def fake_count(**kw):
            seen["count"] = kw
            return 3

        monkeypatch.setattr(search_postgres, "search_events_pg", fake_events)
        monkeypatch.setattr(search, "count_events", fake_count)
        app = FastAPI()
        app.include_router(search.router, prefix="/api")

        async def go():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.get("/api/search", params=params)

        return asyncio.run(go())

    return _get


def test_endpoint_rejects_unknown_body_type(get) -> None:
    assert get({"types": "meetings", "body_type": "wizard"}, {}).status_code == 422


def test_endpoint_passes_body_type_to_list_and_count(get) -> None:
    seen: dict[str, Any] = {}
    r = get({"types": "meetings", "state": "AL", "city": "Tuscaloosa", "body_type": "planning_zoning"}, seen)
    assert r.status_code == 200, r.text
    assert seen["events"]["body_type"] == "planning_zoning"
    assert seen["count"]["body_type"] == "planning_zoning"
