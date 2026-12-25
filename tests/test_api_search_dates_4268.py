"""GET /api/search ?date_from= &date_to= filters every dated type's rows and count (#4268).

The DB layer is mocked: rows are test stand-ins, not warehouse figures.
"""

from __future__ import annotations

import asyncio
import re
from datetime import date
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api.routes import search, search_help_events, search_postgres

FROM, TO = date(2026, 6, 1), date(2026, 11, 30)
RANGE = (FROM, TO)
ISO = (FROM.isoformat(), TO.isoformat())


class _Conn:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql, *params):
        self.calls.append((sql, params))
        return []

    async def fetchval(self, sql, *params):
        self.calls.append((sql, params))
        return 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    async def execute(self, *a):
        return None

    def acquire(self):
        return self

    transaction = acquire


@pytest.fixture
def conn(monkeypatch):
    c = _Conn()

    async def pool():
        return c

    async def nothing(*a, **k):
        return None

    monkeypatch.setattr(search_postgres, "get_db_pool", pool)
    monkeypatch.setattr("api.privacy_redaction.ensure_officials", nothing)
    monkeypatch.setattr("api.routes.news.ensure_place_names", nothing)
    monkeypatch.setattr(search, "_count_cache", {})
    monkeypatch.setattr(search, "_count_cache_ttl", {})
    return c


# type -> (rows, count, the date each leg is kept by)
LEGS = {
    "meetings": (
        search_postgres.search_events_pg,
        search.count_events,
        ["left(em.meeting_date, 10) END)", "(ed.event_date + 0)", "dm.meeting_date"],
    ),
    "decisions": (search_postgres.search_decisions_pg, search.count_decisions, ["dm_day.c1_event_id = d.c1_event_id"]),
    "documents": (search_postgres.search_documents_pg, search.count_documents, ["(event_date + 0)"]),
    "meeting_documents": (
        search_postgres.search_meeting_documents_pg, search.count_meeting_documents, ["(doc_date + 0)"],
    ),
    "bills": (
        search_postgres.search_bills_pg, search.count_bills,
        ["dm_day.c1_event_id = event_bill.c1_event_id", "latest_action_date"],
    ),
    "news": (search_postgres.news_matches, search.count_news, ["(s.story_at AT TIME ZONE 'UTC')::date"]),
    "newsletters": (search_postgres.newsletter_matches, search.count_newsletters, ["(i.week_start + 0)"]),  # #4415
    "events": (
        search_help_events.search_events_listing_pg, search.count_event_listings,
        ["coalesce(e.event_end_date, e.event_date) >= $"],
    ),  # #5252
}


def _days_bound(sql: str, params: tuple[Any, ...]) -> list[tuple[str, Any]]:
    """Every (operator, value) a date clause of this statement is bound to."""
    return [(op, params[int(n) - 1]) for op, n in re.findall(r"(>=|<=) \$(\d+)::(?:date|text)", sql)]


def test_every_dated_type_is_covered() -> None:
    assert set(LEGS) == set(search.DATED_TYPES)


@pytest.mark.parametrize("kind", sorted(LEGS))
@pytest.mark.parametrize("which", [0, 1], ids=["rows", "count"])
def test_both_ends_reach_every_leg(conn, kind, which) -> None:
    fn, legs = LEGS[kind][which], LEGS[kind][2]
    asyncio.run(fn(query="zoning", state="AL", dates=RANGE))
    sql = "\n".join(s for s, _ in conn.calls)
    for leg in legs:
        assert leg in sql
    bound = [b for s, p in conn.calls for b in _days_bound(s, p)]
    assert len(bound) == 2 * len(legs)
    assert {v for op, v in bound if op == ">="} <= {FROM, ISO[0]}
    assert {v for op, v in bound if op == "<="} <= {TO, ISO[1]}


@pytest.mark.parametrize("kind", sorted(LEGS))
@pytest.mark.parametrize("which", [0, 1], ids=["rows", "count"])
def test_no_range_adds_nothing(conn, kind, which) -> None:
    asyncio.run(LEGS[kind][which](query="zoning", state="AL"))
    assert all(not _days_bound(s, p) for s, p in conn.calls)


@pytest.mark.parametrize("kind", sorted(LEGS))
def test_each_count_is_kept_apart_by_range(conn, kind) -> None:
    count = LEGS[kind][1]
    for dates in (None, RANGE, (FROM, None)):
        asyncio.run(count(query="zoning", dates=dates))
    assert len(search._count_cache) == 3


def test_one_end_can_be_open() -> None:
    params: list[Any] = ["x"]
    assert search_postgres.date_range_where("d", (None, TO), params) == ["d <= $2::date"]
    assert params == ["x", TO]


def test_a_browse_with_no_words_keeps_the_date_index() -> None:
    assert search_postgres.text_day("event_date", False) == "event_date"


def _get(params: dict[str, Any]) -> httpx.Response:
    app = FastAPI()
    app.include_router(search.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/search", params=params)

    return asyncio.run(go())


def test_route_leaves_out_types_with_no_date_and_echoes_the_range(conn) -> None:
    res = _get({"q": "zoning dates 4268", "state": "AL", "date_from": "2026-06-01", "counts_only": "true"})
    assert res.status_code == 200
    body = res.json()
    assert set(body["filters"]["types"]) == set(search.DATED_TYPES)
    assert set(body["type_totals"]) <= set(search.DATED_TYPES)
    assert body["filters"]["date_from"] == "2026-06-01"
    assert body["filters"]["date_to"] is None


def test_route_never_widens_to_a_type_not_asked_for(conn) -> None:
    body = _get({"q": "zoning orgs 4268", "types": "organizations", "date_from": "2026-06-01"}).json()
    assert body["filters"]["types"] == []
    assert body["total_results"] == 0


@pytest.mark.parametrize("params", [{"date_from": "2026-06-02", "date_to": "2026-06-01"}, {"date_from": "June"}])
def test_route_refuses_a_bad_range(params) -> None:
    assert _get({"q": "zoning", **params}).status_code == 422
