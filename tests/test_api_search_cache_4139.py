"""#4139: GET /api/search keeps whole answers in a bounded in-process cache.

Every DB leg is mocked, so this runs without a warehouse. A repeat search must run no SQL (no leg is called again),
a publish (new data version) must drop old answers, and an answer missing a leg must never be kept.
"""

from __future__ import annotations

import asyncio
import inspect
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api import search_cache
from api.routes import search, search_postgres


def _client_get(params_list: list[dict[str, Any]]) -> list[httpx.Response]:
    app = FastAPI()
    app.include_router(search.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return [await c.get("/api/search", params=p) for p in params_list]

    return asyncio.run(go())


@pytest.fixture
def legs(monkeypatch):
    """Mock the bills and documents legs, counting every call (a call stands for SQL sent)."""
    calls: list[str] = []

    async def bills_rows(*a, **k):
        calls.append("bills_rows")
        return []

    async def docs_rows(*a, **k):
        calls.append("docs_rows")
        return []

    async def bills_count(*a, **k):
        calls.append("bills_count")
        return 17

    async def docs_count(*a, **k):
        calls.append("docs_count")
        return 4

    monkeypatch.setattr(search_postgres, "search_bills_pg", bills_rows)
    monkeypatch.setattr(search_postgres, "search_documents_pg", docs_rows)
    monkeypatch.setattr(search, "count_bills", bills_count)
    monkeypatch.setattr(search, "count_documents", docs_count)

    async def no_place(q):
        return q, None, None

    monkeypatch.setattr(search_postgres, "detect_place_in_query", no_place)
    monkeypatch.setattr(search_cache, "current_data_version", lambda: "v1")
    return calls


def test_second_identical_search_runs_no_sql(legs):
    first, second = _client_get([{"q": "water", "types": "bills,documents"}] * 2)
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()
    totals = first.json()["type_totals"]
    assert (totals["bills"], totals["documents"]) == (17, 4)
    n_first = len(legs)
    assert n_first == 4  # two row legs + two counts on the first call
    assert search_cache.stats["hits"] == 1
    # The second call sent nothing.
    assert len(legs) == n_first


def test_key_normalizes_q_and_types_and_echoes_the_callers_query(legs):
    a, b = _client_get(
        [
            {"q": "water", "types": "bills,documents"},
            {"q": "  Water  ", "types": "documents,bills"},
        ]
    )
    assert len(legs) == 4  # the second request is a hit
    assert b.json()["type_totals"] == a.json()["type_totals"]
    assert b.json()["query"] == "  Water  "


def test_different_filters_are_different_entries(legs):
    _client_get(
        [
            {"q": "water", "types": "bills"},
            {"q": "water", "types": "bills", "state": "AL"},
        ]
    )
    assert legs.count("bills_count") == 2


def test_counts_only_and_full_call_do_not_share_an_entry(legs):
    full, counts = _client_get(
        [
            {"q": "water", "types": "bills,documents", "limit": 1},
            {
                "q": "water",
                "types": "bills,documents",
                "limit": 1,
                "counts_only": "true",
            },
        ]
    )
    full_totals = full.json()["type_totals"]
    # The tab badges stay the same real counts.
    assert counts.json()["type_totals"] == {
        "bills": full_totals["bills"],
        "documents": full_totals["documents"],
    }
    assert legs.count("bills_count") == 2


def test_a_new_data_version_misses(legs, monkeypatch):
    _client_get([{"q": "water", "types": "bills"}])
    monkeypatch.setattr(search_cache, "current_data_version", lambda: "v2")
    _client_get([{"q": "water", "types": "bills"}])
    assert legs.count("bills_count") == 2


def test_publish_clears_the_cache(legs):
    from api.routes.cache_admin import clear_inner_caches

    _client_get([{"q": "water", "types": "bills"}])
    assert len(search_cache._store) == 1
    assert clear_inner_caches() >= 1
    assert len(search_cache._store) == 0


def test_an_answer_missing_a_leg_is_never_kept(legs, monkeypatch):
    async def hang(*a, **k):
        legs.append("docs_count")
        await asyncio.sleep(5)
        return 9

    monkeypatch.setattr(search, "count_documents", hang)
    monkeypatch.setattr(search, "SUBSEARCH_TIMEOUT_S", 0.05)
    first, _second = _client_get(
        [{"q": "water", "types": "bills,documents", "counts_only": "true"}] * 2
    )
    assert first.json()["type_totals"] == {"bills": 17}
    assert legs.count("bills_count") == 2  # ran again: the partial answer was not kept
    assert search_cache.stats["not_kept"] == 2


def test_cache_is_bounded(legs, monkeypatch):
    monkeypatch.setenv("SEARCH_CACHE_MAX_ENTRIES", "2")
    _client_get([{"q": w, "types": "bills"} for w in ("a1", "b2", "c3")])
    assert len(search_cache._store) == 2


def test_ttl_zero_turns_it_off(legs, monkeypatch):
    monkeypatch.setenv("SEARCH_CACHE_TTL_S", "0")
    _client_get([{"q": "water", "types": "bills"}] * 2)
    assert legs.count("bills_count") == 2


def test_search_takes_no_reader_and_reader_routes_are_refused():
    # /api/search's answer is the same for every reader: it declares no request, session or user.
    assert search_cache._reader_params(inspect.unwrap(search.unified_search)) == []

    async def per_reader(q: str, user: Any = None):  # pragma: no cover - never called
        return {}

    with pytest.raises(TypeError):
        search_cache.cached_search(per_reader)

    from fastapi import Depends, Request

    async def with_request(request: Request, q: str = ""):  # pragma: no cover
        return {}

    async def with_dependency(q: str = "", who: Any = Depends(lambda: None)):  # noqa: B008  # pragma: no cover
        return {}

    for fn in (with_request, with_dependency):
        with pytest.raises(TypeError):
            search_cache.cached_search(fn)


def test_the_data_version_comes_from_the_real_middleware_property(monkeypatch):
    """The key reads ResponseCacheMiddleware.current_version (a property), not a stub (review of #4158)."""
    from core_lib.http.response_cache import (
        ResponseCacheConfig,
        ResponseCacheMiddleware,
    )

    from api.routes import cache_admin

    async def app(scope, receive, send):  # pragma: no cover - never called
        pass

    mw = ResponseCacheMiddleware(
        app, config=ResponseCacheConfig(prefixes=("/api/x",)), initial_version="v-real"
    )
    monkeypatch.setattr(cache_admin, "_middleware_refs", [])
    cache_admin.register_response_cache_middleware(mw)
    assert search_cache.current_data_version() == "v-real"


def test_a_failing_request_leaves_no_lock_behind(legs):
    res = _client_get([{"q": "water", "types": "bills", "facets": "nope"}])[0]
    assert res.status_code == 400
    assert search_cache._locks == {}
