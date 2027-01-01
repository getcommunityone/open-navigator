"""#1225: `counts_only=true` on GET /api/search serves the home picker's badges without the slow row legs.

Every DB leg is mocked, so this runs without a warehouse.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
from fastapi import FastAPI

from api.routes import search, search_postgres


def _get(params: dict[str, Any]) -> httpx.Response:
    app = FastAPI()
    app.include_router(search.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/search", params=params)

    return asyncio.run(go())


def test_counts_only_skips_every_row_leg_and_keeps_real_counts(monkeypatch):
    row_calls: list[str] = []

    async def row_leg(*a, **k):
        row_calls.append("row")
        await asyncio.sleep(5)  # the slow meetings / documents legs on a common word
        return []

    async def bills_count(*a, **k):
        return 17

    async def docs_count(*a, **k):
        return 4

    async def places_count(*a, **k):
        return 6

    monkeypatch.setattr(search_postgres, "search_bills_pg", row_leg)
    monkeypatch.setattr(search_postgres, "search_documents_pg", row_leg)
    monkeypatch.setattr(search_postgres, "search_jurisdictions_pg", row_leg)
    monkeypatch.setattr(search, "count_bills", bills_count)
    monkeypatch.setattr(search, "count_documents", docs_count)
    monkeypatch.setattr(search, "count_jurisdictions", places_count)
    monkeypatch.setattr(search, "SUBSEARCH_TIMEOUT_S", 2.0)

    res = _get({"types": "bills,documents,jurisdictions", "q": "health", "limit": 1, "counts_only": "true"})
    assert res.status_code == 200
    body = res.json()
    assert row_calls == []
    # Places are counted like the rest (#5568), so their number can't be a capped row fetch.
    assert body["type_totals"] == {"bills": 17, "documents": 4, "jurisdictions": 6}
    assert all(v == [] for v in body["results"].values())


def test_counts_only_omits_a_timed_out_count(monkeypatch):
    async def bills_count(*a, **k):
        return 17

    async def hang_docs_count(*a, **k):
        await asyncio.sleep(5)
        return 99

    monkeypatch.setattr(search, "count_bills", bills_count)
    monkeypatch.setattr(search, "count_documents", hang_docs_count)
    monkeypatch.setattr(search, "SUBSEARCH_TIMEOUT_S", 0.05)

    res = _get({"types": "bills,documents", "q": "health", "limit": 1, "counts_only": "true"})
    assert res.status_code == 200
    assert res.json()["type_totals"] == {"bills": 17}


def test_counts_only_keeps_org_type_facets(monkeypatch):
    async def org_facets(**k):
        return {"selected": 12, "nonprofit": 10, "church": 2}

    monkeypatch.setattr(search, "count_organization_types", org_facets)

    res = _get({"types": "organizations", "facets": "org_type", "state": "AL", "limit": 1, "counts_only": "true"})
    assert res.status_code == 200
    body = res.json()
    assert body["type_totals"] == {"organizations": 12}
    assert body["org_type_totals"] == {"nonprofit": 10, "church": 2}


def test_counts_only_returns_unscoped_leaders_total_and_skips_row_leg(monkeypatch):
    row_calls: list[str] = []
    seen_kwargs: list[dict[str, Any]] = []

    async def row_leg(*a, **k):
        row_calls.append("row")
        return []

    async def leaders_count(*a, **k):
        seen_kwargs.append(dict(k))
        return 92058

    monkeypatch.setattr(search_postgres, "search_officials_pg", row_leg)
    monkeypatch.setattr(search, "count_leaders", leaders_count)

    res = _get({"types": "leaders", "limit": 1, "counts_only": "true"})
    assert res.status_code == 200
    body = res.json()
    assert row_calls == []
    assert seen_kwargs == [{"query": None, "state": None, "city": None, "county_fips": None}]
    assert body["type_totals"] == {"leaders": 92058}
    assert all(v == [] for v in body["results"].values())


def test_a_database_error_leaves_the_officials_count_out_and_is_not_kept(monkeypatch):
    """#5887: "Officials 0" on a database error is a made-up number. The total is left out, and no cache keeps the answer."""
    degraded: list[bool] = []

    async def bills_count(*a, **k):
        return 17

    async def down():
        raise ConnectionError("database is restarting")

    monkeypatch.setattr(search_postgres, "get_db_pool", down)
    monkeypatch.setattr(search, "count_bills", bills_count)
    monkeypatch.setattr(search, "_count_cache", {})
    monkeypatch.setattr(search.search_cache, "mark_degraded", lambda: degraded.append(True))

    res = _get({"types": "leaders,bills", "limit": 1, "counts_only": "true"})
    assert res.status_code == 200
    assert res.json()["type_totals"] == {"bills": 17}
    assert degraded == [True]
    assert search._count_cache == {}


def test_without_counts_only_the_row_legs_still_run(monkeypatch):
    calls: list[str] = []

    async def bills_rows(*a, **k):
        calls.append("rows")
        return []

    async def bills_count(*a, **k):
        return 3

    monkeypatch.setattr(search_postgres, "search_bills_pg", bills_rows)
    monkeypatch.setattr(search, "count_bills", bills_count)

    res = _get({"types": "bills", "state": "AL", "limit": 1})
    assert res.status_code == 200
    assert calls == ["rows"]
    assert res.json()["type_totals"]["bills"] == 3
