"""#5992: a count that fails is left out of the search totals. A 0 would be a made-up number. No database."""

from __future__ import annotations

import asyncio
import inspect
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import search, search_postgres

#: What each type's count is asked with, so it reaches the database.
COUNTS: dict[str, dict[str, Any]] = {
    "count_organizations": {"state": "AL"}, "count_leaders": {"state": "AL"}, "count_persons": {"state": "AL"},
    "count_events": {"query": "parks"}, "count_decisions": {"query": "parks"}, "count_bills": {"query": "parks"},
    "count_documents": {"query": "parks"}, "count_meeting_documents": {"query": "parks"}, "count_topics": {"query": "parks"},
    "count_causes": {"query": "parks"}, "count_questions": {"query": "parks"}, "count_grants": {"state": "AL"},
    "count_grant_opportunities": {"query": "parks"}, "count_news": {"query": "parks"}, "count_newsletters": {"query": "parks"},
    "count_jurisdictions": {"query": "parks"}, "count_public_help": {"query": "parks"}, "count_event_listings": {"query": "parks"},
}  # fmt: skip


class _Down:
    """A pool whose every query fails with ``error``."""

    def __init__(self, error: Exception):
        self.error = error

    def acquire(self):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_: Any):
        return False

    async def _fail(self, *_: Any, **__: Any):
        raise self.error

    fetch = fetchrow = fetchval = execute = _fail


@pytest.fixture
def down(monkeypatch):
    def use(error: Exception) -> list[bool]:
        degraded: list[bool] = []

        async def pool():
            return _Down(error)

        monkeypatch.setattr(search_postgres, "get_db_pool", pool)
        monkeypatch.setattr(search, "_count_cache", {})
        monkeypatch.setattr(search.search_cache, "mark_degraded", lambda: degraded.append(True))
        return degraded

    return use


def test_every_count_is_covered() -> None:
    ours = {n for n, f in inspect.getmembers(search, inspect.iscoroutinefunction) if n.startswith("count_")}
    # The facets answer None, never 0, and have their own test (#1221).
    assert ours - {"count_organization_types"} == set(COUNTS)


@pytest.mark.parametrize("name", sorted(COUNTS))
def test_a_count_raises_on_a_database_error(down, name) -> None:
    down(ConnectionError("database is restarting"))
    with pytest.raises(ConnectionError):
        asyncio.run(getattr(search, name)(**COUNTS[name]))
    assert search._count_cache == {}


def _get(params: dict[str, Any]) -> httpx.Response:
    app = FastAPI()
    app.include_router(search.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/search", params=params)

    return asyncio.run(go())


@pytest.mark.parametrize(
    ("error", "kept"),
    [
        (ConnectionError("database is restarting"), False),
        # A table this site doesn't publish isn't a failure: the total is left out and the answer can be kept.
        (asyncpg.exceptions.UndefinedTableError("relation does not exist"), True),
    ],
)
def test_search_leaves_the_total_out(down, monkeypatch, error, kept) -> None:
    degraded = down(error)

    async def bills(*_: Any, **__: Any) -> int:
        return 17

    monkeypatch.setattr(search, "count_bills", bills)
    res = _get({"types": "bills,causes,decisions,topics", "q": "parks 5992", "limit": 1, "counts_only": "true"})
    assert res.status_code == 200
    assert res.json()["type_totals"] == {"bills": 17}
    assert degraded == ([] if kept else [True])


def test_a_missing_table_still_lets_a_misspelling_be_corrected(down, monkeypatch) -> None:
    """A search with a failed count isn't retried under another spelling. A table we don't publish must not stop that."""
    down(asyncpg.exceptions.UndefinedTableError("relation does not exist"))
    asked: list[str] = []

    async def none(*_: Any, **__: Any) -> int:
        return 0

    async def suggest(q: str) -> None:
        asked.append(q)

    monkeypatch.setattr(search, "count_bills", none)
    monkeypatch.setattr(search_postgres, "suggest_corrected_query", suggest)
    _get({"types": "bills,causes", "q": "paarks 5992", "limit": 1, "counts_only": "true"})
    assert asked == ["paarks 5992"]
