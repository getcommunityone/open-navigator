"""#4141: a misspelled query that matches nothing is searched once under its nearest real spelling, in every type.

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


def _bill(title: str) -> search_postgres.SearchResult:
    return search_postgres.SearchResult(
        result_type="bill", title=title, subtitle="", description="", url="/bills/1", score=1.0, metadata={}
    )


def _mock(monkeypatch, *, known: str, suggestion: str | None):
    """Bills match only `known`; the lexicon suggests `suggestion` for anything else."""
    seen: dict[str, list] = {"bills": [], "counts": [], "suggest": []}

    async def no_place(q):
        return q, None, None

    async def bills(query=None, *a, **k):
        seen["bills"].append(query)
        return [_bill("Walt Maddox budget")] if query == known else []

    async def bills_count(query=None, *a, **k):
        seen["counts"].append(query)
        return 3 if query == known else 0

    async def suggest(raw):
        seen["suggest"].append(raw)
        return suggestion

    monkeypatch.setattr(search_postgres, "detect_place_in_query", no_place)
    monkeypatch.setattr(search_postgres, "search_bills_pg", bills)
    monkeypatch.setattr(search_postgres, "suggest_corrected_query", suggest)
    monkeypatch.setattr(search, "count_bills", bills_count)
    return seen


def test_misspelled_query_is_searched_under_its_real_spelling(monkeypatch):
    seen = _mock(monkeypatch, known="walt maddox", suggestion="walt maddox")
    body = _get({"types": "bills", "q": "walt madddox"}).json()
    assert body["corrected_query"] == "walt maddox"
    assert body["corrected_from"] == "walt madddox"
    assert body["query"] == "walt maddox"
    assert body["type_totals"]["bills"] == 3
    assert [r["title"] for r in body["results"]["bills"]] == ["Walt Maddox budget"]
    assert seen["suggest"] == ["walt madddox"]  # corrected once, never again on the retry


def test_picker_counts_use_the_same_corrected_spelling(monkeypatch):
    seen = _mock(monkeypatch, known="walt maddox", suggestion="walt maddox")
    body = _get({"types": "bills", "q": "walt madddox", "limit": 1, "counts_only": "true"}).json()
    assert body["corrected_query"] == "walt maddox"
    assert body["type_totals"] == {"bills": 3}
    assert seen["counts"] == ["walt madddox", "walt maddox"]


def test_correct_spelling_after_a_typo_is_not_marked_corrected(monkeypatch):
    """#4184: the typo response must not stick its correction fields onto the cached correct spelling."""
    _mock(monkeypatch, known="walt maddox", suggestion="walt maddox")
    typo = _get({"types": "bills", "q": "walt madddox"}).json()
    assert typo["corrected_query"] == "walt maddox"
    assert typo["corrected_from"] == "walt madddox"
    typed = _get({"types": "bills", "q": "walt maddox"}).json()
    assert typed["corrected_query"] is None
    assert typed["corrected_from"] is None
    assert typed["query"] == "walt maddox"
    assert typed["type_totals"]["bills"] == 3


def test_query_with_matches_as_typed_is_never_changed(monkeypatch):
    seen = _mock(monkeypatch, known="walt maddox", suggestion="walt madox")
    body = _get({"types": "bills", "q": "walt maddox"}).json()
    assert body["corrected_query"] is None
    assert body["corrected_from"] is None
    assert body["query"] == "walt maddox"
    assert seen["suggest"] == []


def test_no_suggestion_answers_as_typed(monkeypatch):
    _mock(monkeypatch, known="walt maddox", suggestion=None)
    body = _get({"types": "bills", "q": "zzqx"}).json()
    assert body["corrected_query"] is None
    assert body["total_results"] == 0


def test_correction_that_also_finds_nothing_keeps_the_typed_query(monkeypatch):
    _mock(monkeypatch, known="walt maddox", suggestion="walt madden")
    body = _get({"types": "bills", "q": "walt madddox"}).json()
    assert body["corrected_query"] is None
    assert body["query"] == "walt madddox"


def test_failed_leg_is_not_retried(monkeypatch):
    seen = _mock(monkeypatch, known="walt maddox", suggestion="walt maddox")

    async def broken_count(*a, **k):
        raise RuntimeError("db down")

    monkeypatch.setattr(search, "count_bills", broken_count)
    body = _get({"types": "bills", "q": "walt madddox"}).json()
    assert body["corrected_query"] is None
    assert seen["suggest"] == []


def test_documents_corrected_on_their_own_do_not_count_as_typed_matches():
    doc = search.SearchResult(
        result_type="document", title="t", subtitle="", description="", url="", score=1.0,
        metadata={"corrected_query": "walt maddox"},
    )
    assert search._as_typed_total({"documents": 2, "bills": 0}, [doc]) == 0
    assert search._as_typed_total({"documents": 0, "bills": 1}, [doc]) == 1


def test_a_quoted_name_is_never_corrected():
    """#4366: "CareJourney" isn't in any meeting. It must not become "Carney" and list 2,335 of them."""

    class _Conn:
        async def fetchrow(self, *_a):
            return {"word": "carney", "exact": False}

    assert asyncio.run(search_postgres._suggest_corrected_query(_Conn(), "CareJourney")) == "carney"
    assert asyncio.run(search_postgres._suggest_corrected_query(_Conn(), '"CareJourney"')) is None
