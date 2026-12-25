"""#5243: the question and cause menus and their lists cover the same thing, and say what it is."""
from __future__ import annotations

from contextlib import asynccontextmanager

import pytest

from api.routes import browse

_SUMMARY = [
    {"entity_type": et, "state_code": st, "transcript_count": n, "entity_count": 1}
    for et, st, n in [
        ("topic", None, 900), ("topic", "AL", 90), ("question", None, 500), ("question", "AL", 5),
        ("cause", None, 5052), ("cause", "AL", 7), ("place", None, 999), ("place", "AL", 99),
    ]
]


class _Pool:
    def __init__(self, rows):
        self.rows, self.calls = rows, []

    @asynccontextmanager
    async def acquire(self):
        yield self

    async def fetch(self, sql, *params):
        self.calls.append((sql, params))
        return self.rows


def _use(monkeypatch, rows):
    pool = _Pool(rows)

    async def get():
        return pool

    monkeypatch.setattr(browse, "get_db_pool", get)
    return pool


@pytest.mark.asyncio
async def test_summary_keeps_questions_and_causes_national_and_says_so(monkeypatch):
    _use(monkeypatch, _SUMMARY)
    got = {c.entity_type: (c.transcript_count, c.scope) for c in (await browse.browse_summary(state="al")).categories}
    assert got == {
        "topic": (90, "state"), "place": (99, "state"), "question": (500, "national"), "cause": (5052, "national"),
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("entity_type,scope", [("cause", "national"), ("question", "national"), ("topic", "state")])
async def test_top_items_scope_matches_the_summary(monkeypatch, entity_type, scope):
    pool = _use(monkeypatch, [])
    got = await browse.browse_top_items(entity_type=entity_type, state="AL", limit=5)
    assert got.scope == scope
    assert ("AL" in pool.calls[0][1]) is (scope == "state")
