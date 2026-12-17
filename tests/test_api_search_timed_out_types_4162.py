"""A timed-out list is named in `timed_out_types` (#4162).

The search API already omits a count that timed out from `type_totals`. The results page also needs to know when a
type's LIST timed out, so it can say "this took too long, try again" instead of "no results". No database: every leg
is faked.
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


def test_timed_out_list_and_count_are_named_and_never_reported_as_zero(monkeypatch):
    async def hang_list(*a, **k):
        await asyncio.sleep(5)
        return []

    async def hang_count(*a, **k):
        await asyncio.sleep(5)
        return 119_197

    async def empty_list(*a, **k):
        return []

    async def zero_count(*a, **k):
        return 0

    monkeypatch.setattr(search_postgres, "search_events_pg", hang_list)
    monkeypatch.setattr(search, "count_events", hang_count)
    monkeypatch.setattr(search_postgres, "search_bills_pg", empty_list)
    monkeypatch.setattr(search, "count_bills", zero_count)
    monkeypatch.setattr(search, "SUBSEARCH_TIMEOUT_S", 0.05)

    res = _get({"q": "data centers timeout 4162", "types": "meetings,bills", "state": "AL", "limit": 20})
    assert res.status_code == 200
    body = res.json()
    assert body["timed_out_types"] == ["meetings"]
    # The timed-out count is left out (unavailable), never a made-up 0.
    assert "meetings" not in body["type_totals"]
    # A real zero stays a zero.
    assert body["type_totals"]["bills"] == 0


def test_failed_list_that_did_not_time_out_is_not_named(monkeypatch):
    async def broken_list(*a, **k):
        raise RuntimeError("boom")

    async def bills_count(*a, **k):
        return 3

    monkeypatch.setattr(search_postgres, "search_bills_pg", broken_list)
    monkeypatch.setattr(search, "count_bills", bills_count)

    res = _get({"q": "broken list 4162", "types": "bills", "state": "AL", "limit": 20})
    assert res.status_code == 200
    body = res.json()
    assert body["timed_out_types"] == []
    assert body["type_totals"]["bills"] == 3


def test_no_timeout_gives_an_empty_list(monkeypatch):
    async def bills_list(*a, **k):
        return []

    async def bills_count(*a, **k):
        return 0

    monkeypatch.setattr(search_postgres, "search_bills_pg", bills_list)
    monkeypatch.setattr(search, "count_bills", bills_count)

    res = _get({"q": "quick 4162", "types": "bills", "state": "AL", "limit": 20})
    assert res.status_code == 200
    assert res.json()["timed_out_types"] == []
