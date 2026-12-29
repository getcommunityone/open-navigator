"""Place search finds a town by its Wikidata nickname (#4425).

The DB layer is mocked: the rows are test stand-ins, not warehouse figures.
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from api.routes import search_postgres as sp


def _branches(with_nicknames: bool, query: str | None = "magic city"):
    return sp._jurisdiction_branches(query, "AL", None, None, None, None, None, None, False, with_nicknames=with_nicknames)


def test_words_also_match_a_nickname_when_the_table_is_served() -> None:
    (place, *_), params = _branches(True)
    assert "unnest(pn.nicknames) nick" in place
    assert "jurisdiction_id = ANY(ARRAY(SELECT pn.jurisdiction_id FROM place_nickname pn" in place
    assert "GREATEST(" in place and "as matched_nickname" in place
    assert params[0] == "magic city" and params[-1] == "AL"


def test_without_the_table_places_match_by_name_only() -> None:
    (place, *_), _ = _branches(False)
    assert "place_nickname" not in place
    assert "NULL::text as matched_nickname" in place


def test_no_words_never_reads_nicknames() -> None:
    (place, *_), _ = _branches(True, query=None)
    assert "place_nickname" not in place


def test_every_union_branch_has_the_nickname_column() -> None:
    branches, _ = sp._jurisdiction_branches("magic", None, None, ["city", "special_district"], None, None, None, None, False, with_nicknames=True)
    assert len(branches) == 2
    assert all("matched_nickname" in b for b in branches)


class _Conn:
    def __init__(self, served: bool, rows: list[dict] | None = None) -> None:
        self.served, self.rows = served, rows or []
        self.sql: list[str] = []

    async def fetchval(self, sql, *params):
        self.sql.append(sql)
        return self.served

    async def fetch(self, sql, *params):
        self.sql.append(sql)
        return self.rows

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    def acquire(self):
        return self


@pytest.fixture
def fresh(monkeypatch):
    # ``at is None`` means never checked (#4471); do not use 0.0 (young monotonic clocks).
    monkeypatch.setattr(sp, "_NICKNAMES_SERVED", {"ok": False, "at": None})


ROW: dict[str, Any] = {
    "name": "Birmingham", "type": "city", "state_code": "AL", "state": "Alabama", "county": "Jefferson County",
    "geoid": "0107000", "population": 196644, "latitude": None, "longitude": None, "website_url": None,
    "jurisdiction_id": "birmingham_0107000", "district_function_code": None, "district_function": None,
    "is_tracked": None, "tracked_rank": 0, "score": 0.1, "matched_nickname": "The Magic City",
}


def test_a_nickname_match_says_so(monkeypatch, fresh) -> None:
    conn = _Conn(served=True, rows=[ROW])

    async def pool():
        return conn

    monkeypatch.setattr(sp, "get_db_pool", pool)
    (r,) = asyncio.run(sp.search_jurisdictions_pg("magic city", state="AL"))
    assert r.description.endswith("• Also called The Magic City")
    assert r.metadata["nickname"] == "The Magic City"
    assert "place_nickname" in conn.sql[-1]


def test_never_checked_cache_queries_when_monotonic_is_under_five_minutes(monkeypatch, fresh) -> None:
    """#4471: a never-checked cache must call to_regclass even on a young CI runner."""
    monkeypatch.setattr("time.monotonic", lambda: 12.0)
    conn = _Conn(served=True)
    assert asyncio.run(sp.place_nicknames_served(conn)) is True
    assert len(conn.sql) == 1
    assert "to_regclass('place_nickname')" in conn.sql[0]


def test_an_unserved_table_is_checked_again_only_after_five_minutes(monkeypatch, fresh) -> None:
    clock = {"t": 12.0}
    monkeypatch.setattr("time.monotonic", lambda: clock["t"])
    conn = _Conn(served=False)
    assert asyncio.run(sp.place_nicknames_served(conn)) is False
    assert asyncio.run(sp.place_nicknames_served(conn)) is False
    assert len(conn.sql) == 1
    clock["t"] = 320.0  # past the 300s TTL
    assert asyncio.run(sp.place_nicknames_served(conn)) is False
    assert len(conn.sql) == 2


class _SlowConn(_Conn):
    """A connection whose table check takes a moment, so a second caller arrives while it runs (#5086)."""

    async def fetchval(self, sql: str, *args: Any) -> Any:
        self.sql.append(sql)
        await asyncio.sleep(0.05)
        return True


def test_callers_during_a_running_check_wait_for_its_answer(monkeypatch, fresh) -> None:
    """#5086: the place listing and its count ask at the same time; both must hear "served"."""
    conn = _SlowConn(served=True)

    async def both():
        return await asyncio.gather(sp.place_nicknames_served(conn), sp.place_nicknames_served(conn))

    assert asyncio.run(both()) == [True, True]
    assert len(conn.sql) == 1
    assert "pending" not in sp._NICKNAMES_SERVED


def test_a_failed_check_answers_every_waiting_caller(monkeypatch, fresh) -> None:
    class _Broken(_Conn):
        async def fetchval(self, sql: str, *args: Any) -> Any:
            await asyncio.sleep(0.05)
            raise RuntimeError("database away")

    conn = _Broken(served=True)

    async def both():
        return await asyncio.gather(sp.place_nicknames_served(conn), sp.place_nicknames_served(conn))

    assert asyncio.run(both()) == [False, False]
    assert "pending" not in sp._NICKNAMES_SERVED
