"""Unserved search types are reported in `unserved_types` instead of 0 (#4330).

When a serving database omits ``public.mdm_organization``, ``public.mdm_organization_nonprofit``,
or ``public."grant"`` (or when ``persons`` is requested while disabled), ``GET /api/search`` skips
those legs, leaves them out of ``type_totals``, and names them in ``unserved_types``. No database
required: the pool and search legs are faked.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api.routes import search, search_postgres


@pytest.fixture(autouse=True)
def _clean_caches():
    search._table_presence_cache.clear()
    search.search_cache.clear_search_cache()
    yield
    search._table_presence_cache.clear()
    search.search_cache.clear_search_cache()


class _FakeConn:
    def __init__(self, presence: dict[str, bool], fail: Exception | None = None):
        self._presence = presence
        self._fail = fail
        self.calls = 0

    async def fetch(self, sql: str, tables: list[str]):
        self.calls += 1
        if self._fail is not None:
            raise self._fail
        return [(t, self._presence.get(t, True)) for t in tables]


class _Acquire:
    def __init__(self, conn: _FakeConn):
        self._conn = conn

    async def __aenter__(self) -> _FakeConn:
        return self._conn

    async def __aexit__(self, *args) -> None:
        return None


class _FakePool:
    def __init__(self, conn: _FakeConn):
        self._conn = conn

    def acquire(self) -> _Acquire:
        return _Acquire(self._conn)


def _get(params: dict[str, Any]) -> httpx.Response:
    app = FastAPI()
    app.include_router(search.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/search", params=params)

    return asyncio.run(go())


def _stub_pool(monkeypatch, presence: dict[str, bool], fail: Exception | None = None) -> _FakeConn:
    conn = _FakeConn(presence, fail=fail)

    async def fake_pool():
        return _FakePool(conn)

    monkeypatch.setattr(search_postgres, "get_db_pool", fake_pool)
    return conn


def test_missing_org_and_grant_tables_report_unserved_and_omit_zero(monkeypatch):
    _stub_pool(
        monkeypatch,
        {
            "public.mdm_organization": False,
            "public.mdm_organization_nonprofit": False,
            'public."grant"': False,
        },
    )
    called: list[str] = []

    async def should_not_run(name: str):
        called.append(name)
        return []

    monkeypatch.setattr(search_postgres, "search_organizations_pg", lambda *a, **k: should_not_run("orgs_list"))
    monkeypatch.setattr(search, "count_organizations", lambda *a, **k: should_not_run("orgs_count"))
    monkeypatch.setattr(search_postgres, "search_grants_pg", lambda *a, **k: should_not_run("grants_list"))
    monkeypatch.setattr(search, "count_grants", lambda *a, **k: should_not_run("grants_count"))
    monkeypatch.setattr(search_postgres, "suggest_corrected_query", lambda *a, **k: should_not_run("spell"))

    res = _get({"q": "museum 4330", "types": "organizations,grants", "state": "AL", "limit": 20})
    assert res.status_code == 200
    body = res.json()
    assert body["unserved_types"] == ["grants", "organizations"]
    assert "organizations" not in body["type_totals"]
    assert "grants" not in body["type_totals"]
    assert body["results"]["organizations"] == []
    assert body["results"]["grants"] == []
    assert called == []


def test_missing_nonprofit_satellite_marks_organizations_unserved(monkeypatch):
    _stub_pool(
        monkeypatch,
        {
            "public.mdm_organization": True,
            "public.mdm_organization_nonprofit": False,
        },
    )
    res = _get({"q": "museum sat 4330", "types": "organizations", "state": "AL", "counts_only": "true"})
    assert res.status_code == 200
    body = res.json()
    assert body["unserved_types"] == ["organizations"]
    assert body["type_totals"] == {}


def test_partial_unserved_keeps_served_type_results_and_counts(monkeypatch):
    _stub_pool(
        monkeypatch,
        {
            "public.mdm_organization": False,
            "public.mdm_organization_nonprofit": False,
        },
    )

    async def meetings_list(*a, **k):
        return []

    async def meetings_count(*a, **k):
        return 12

    monkeypatch.setattr(search_postgres, "search_events_pg", meetings_list)
    monkeypatch.setattr(search, "count_events", meetings_count)

    res = _get({"q": "museum partial 4330", "types": "meetings,organizations", "state": "AL"})
    assert res.status_code == 200
    body = res.json()
    assert body["unserved_types"] == ["organizations"]
    assert "organizations" not in body["type_totals"]
    assert body["type_totals"]["meetings"] == 12
    assert body["total_results"] == 12


def test_disabled_persons_reported_only_when_explicitly_requested(monkeypatch):
    _stub_pool(monkeypatch, {})

    async def bills_list(*a, **k):
        return []

    async def bills_count(*a, **k):
        return 0

    async def no_suggestion(*a, **k):
        return None

    monkeypatch.setattr(search_postgres, "search_bills_pg", bills_list)
    monkeypatch.setattr(search, "count_bills", bills_count)
    monkeypatch.setattr(search_postgres, "suggest_corrected_query", no_suggestion)
    monkeypatch.setattr(search, "PERSONS_SEARCH_ENABLED", False)

    res = _get({"q": "smith 4330", "types": "persons,bills", "state": "AL"})
    assert res.status_code == 200
    body = res.json()
    assert body["unserved_types"] == ["persons"]
    assert "persons" not in body["type_totals"]
    assert body["type_totals"]["bills"] == 0

    # Omitted types does not list disabled persons as unserved.
    for fn in (
        "search_officials_pg", "search_events_pg", "search_organizations_pg",
        "search_bills_pg", "search_grants_pg", "search_grant_opportunities_pg",
        "search_news_pg", "search_newsletters_pg", "search_topics_pg",
        "search_decisions_pg", "search_questions_pg", "search_documents_pg",
        "search_meeting_documents_pg", "search_causes_pg", "search_jurisdictions_pg",
    ):
        monkeypatch.setattr(search_postgres, fn, bills_list)
    for fn in (
        "count_leaders", "count_events", "count_decisions", "count_bills",
        "count_documents", "count_meeting_documents", "count_topics",
        "count_causes", "count_questions", "count_grant_opportunities",
        "count_news", "count_newsletters", "count_grants",
    ):
        monkeypatch.setattr(search, fn, bills_count)

    res_all = _get({"q": "smith 4330", "state": "AL", "counts_only": "true"})
    assert res_all.status_code == 200
    assert "persons" not in res_all.json()["unserved_types"]


def test_present_tables_return_empty_unserved_list(monkeypatch):
    _stub_pool(
        monkeypatch,
        {
            "public.mdm_organization": True,
            "public.mdm_organization_nonprofit": True,
            'public."grant"': True,
        },
    )

    async def empty_list(*a, **k):
        return []

    async def org_count(*a, **k):
        return 3

    monkeypatch.setattr(search_postgres, "search_organizations_pg", empty_list)
    monkeypatch.setattr(search, "count_organizations", org_count)

    res = _get({"types": "organizations", "state": "AL"})
    assert res.status_code == 200
    body = res.json()
    assert body["unserved_types"] == []
    assert body["type_totals"]["organizations"] == 3


def test_table_check_failure_fails_open_without_caching(monkeypatch):
    conn = _stub_pool(monkeypatch, {}, fail=RuntimeError("db down"))
    out = asyncio.run(search._find_unserved_types(["organizations"]))
    assert out == set()
    assert search._table_presence_cache == {}
    assert conn.calls == 1
