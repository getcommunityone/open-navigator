"""Quoted zero-result search returns optional meetings_searched (#4366 slice 3).

Mocked DB tests: no warehouse required.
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


def _mock(monkeypatch, *, doc_hits: int, total_docs: int, raise_total: bool = False):
    seen_total_calls: list[dict[str, Any]] = []

    async def no_place(q):
        return q, None, None

    async def no_suggest(_raw):
        return None

    async def docs(*_a, **_k):
        return []

    async def count_docs(query=None, state=None, city=None, county_fips=None, dates=None):
        if query is None:
            seen_total_calls.append({"state": state, "city": city})
            if raise_total:
                raise RuntimeError("boom")
            return total_docs
        return doc_hits

    monkeypatch.setattr(search_postgres, "detect_place_in_query", no_place)
    monkeypatch.setattr(search_postgres, "suggest_corrected_query", no_suggest)
    monkeypatch.setattr(search_postgres, "search_documents_pg", docs)
    monkeypatch.setattr(search, "count_documents", count_docs)
    return seen_total_calls


def test_quoted_zero_results_attaches_meetings_searched(monkeypatch) -> None:
    calls = _mock(monkeypatch, doc_hits=0, total_docs=365421)
    body = _get({"types": "documents", "q": '"Metopio"', "counts_only": "true"}).json()
    assert body["total_results"] == 0
    assert body["meetings_searched"] == 365421
    assert len(calls) == 1


def test_unquoted_or_nonzero_results_omit_meetings_searched(monkeypatch) -> None:
    calls = _mock(monkeypatch, doc_hits=0, total_docs=365421)
    body_unquoted = _get({"types": "documents", "q": "Metopio", "counts_only": "true"}).json()
    assert "meetings_searched" not in body_unquoted
    assert calls == []

    _mock(monkeypatch, doc_hits=2, total_docs=365421)
    body_nonzero = _get({"types": "documents", "q": '"Delta Dental"', "counts_only": "true"}).json()
    assert body_nonzero["total_results"] == 2
    assert "meetings_searched" not in body_nonzero


def test_meetings_searched_failure_degrades_gracefully(monkeypatch) -> None:
    _mock(monkeypatch, doc_hits=0, total_docs=0, raise_total=True)
    body = _get({"types": "documents", "q": '"Arcadia Analytics"', "counts_only": "true"}).json()
    assert body["total_results"] == 0
    assert "meetings_searched" not in body
