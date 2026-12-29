"""Past Our Town Weekly editions as a /api/search type (#4415): the SQL, the result and the route.

The DB layer is mocked: the rows are test stand-ins, not warehouse figures.
"""

from __future__ import annotations

import asyncio
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api.routes import search, search_postgres

ROOT = Path(__file__).resolve().parents[1]
ROW = {
    "jurisdiction_id": "birmingham_0107000",
    "week_start": date(2026, 4, 27),
    "matching_lines": 5,
    "display_name": "Birmingham, Alabama",
    "jurisdiction_name": "Birmingham",
    "state_code": "AL",
    "jurisdiction_type": "city",
    "title": "A new data center ordinance",
    "summary": None,
    "body_name": "City Council",
    "decision_statement": None,
}
SNIPPET = "A new <mark>data</mark> <mark>center</mark> ordinance"


class _Conn:
    def __init__(self, rows: list[dict] | None = None, n: int = 0) -> None:
        self.rows, self.n = rows or [], n
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql, *params):
        self.calls.append((sql, params))
        if "ts_headline" in sql:  # Postgres marks the words: the stand-in returns each line it was given
            return [{"snippet": line} for line in params[1]]
        return self.rows

    async def fetchval(self, sql, *params):
        self.calls.append((sql, params))
        return self.n

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    def acquire(self):
        return self


@pytest.fixture
def use(monkeypatch):
    def _use(conn: _Conn) -> _Conn:
        async def pool():
            return conn

        monkeypatch.setattr(search_postgres, "get_db_pool", pool)
        monkeypatch.setattr(search, "_count_cache", {})
        monkeypatch.setattr(search, "_count_cache_ttl", {})
        return conn

    return _use


def test_the_query_uses_the_same_text_as_the_index() -> None:
    model = (ROOT / "dbt_project/models/marts/weekly_edition_item.sql").read_text()
    expr = "to_tsvector('english', coalesce(title, '') || ' ' || coalesce(summary, ''))"
    assert f'"{expr}"' in model
    assert search_postgres.NEWSLETTER_LINE_TSV == expr.replace("title", "i.title").replace("summary", "i.summary")
    sql, _ = search_postgres.newsletter_matches_sql("data center")
    assert f"{search_postgres.NEWSLETTER_LINE_TSV} @@ plainto_tsquery('english', $1::text)" in sql


def test_words_find_each_line_once_in_its_own_places_edition() -> None:
    sql, params = search_postgres.newsletter_matches_sql("data center", state="al", city="Tuscaloosa")
    assert "i.from_jurisdiction_id = i.jurisdiction_id" in sql
    assert "GROUP BY jurisdiction_id, week_start" in sql
    assert "ORDER BY max(rank) DESC, week_start DESC" in sql
    assert "StartSel=<mark>, StopSel=</mark>" in search_postgres.NEWSLETTER_SNIPPET_SQL
    assert "j.state_code = $1" in sql and params[0] == "AL"
    assert "tuscaloosa" in [str(p).lower() for p in params]
    assert params[-1] == search_postgres.NEWSLETTER_CANDIDATE_CAP


def test_no_words_lists_the_newest_editions_that_had_a_meeting() -> None:
    sql, params = search_postgres.newsletter_matches_sql(None, state="AL", cap=40)
    assert "NOT e.is_quiet" in sql
    assert "ORDER BY e.week_start DESC" in sql
    assert "weekly_edition_item" not in sql
    assert params == ["AL", 40]


@pytest.mark.parametrize("words", ["zoning", None])
def test_the_count_has_no_cap(words) -> None:
    sql, params = search_postgres.newsletter_matches_sql(words, state="AL", count_only=True)
    assert "count(*)" in sql and "LIMIT" not in sql
    assert search_postgres.NEWSLETTER_CANDIDATE_CAP not in params


def test_the_result_links_to_the_edition() -> None:
    r = asdict(search_postgres.newsletter_result({**ROW, "snippet": SNIPPET}))
    assert r["result_type"] == "newsletter"
    assert r["title"] == "Our Town Weekly · Birmingham · week of Apr 27, 2026"
    assert r["subtitle"] == "5 matching lines • Birmingham, Alabama"
    assert r["description"] == SNIPPET
    assert r["url"] == "/this-week/birmingham_0107000/2026-04-27"
    assert r["metadata"]["week_start"] == "2026-04-27"  # a string on the wire
    one = asdict(search_postgres.newsletter_result({**ROW, "matching_lines": 1, "snippet": None}))
    assert one["subtitle"].startswith("1 matching line •")
    assert one["description"] == ""
    browse = asdict(search_postgres.newsletter_result({**ROW, "matching_lines": None, "snippet": None}))
    assert browse["subtitle"] == "Birmingham, Alabama"


def test_a_later_page_asks_for_enough_editions(use) -> None:
    conn = use(_Conn(rows=[ROW] * 3))
    out = asyncio.run(search_postgres.search_newsletters_pg("zoning", limit=20, offset=300))
    assert conn.calls[0][1][-1] == 320
    assert out == []  # the stand-in returned 3 rows, all before the page


def test_a_failing_leg_is_no_results_not_an_error(monkeypatch) -> None:
    async def boom():
        raise RuntimeError("down")

    monkeypatch.setattr(search_postgres, "get_db_pool", boom)
    assert asyncio.run(search_postgres.search_newsletters_pg("zoning")) == []


def _get(params: dict[str, Any]) -> httpx.Response:
    app = FastAPI()
    app.include_router(search.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/search", params=params)

    return asyncio.run(go())


def test_route_returns_newsletters_and_their_count(use) -> None:
    use(_Conn(rows=[ROW], n=94))
    body = _get({"q": "data center 4415", "types": "newsletters", "state": "AL"}).json()
    assert [r["url"] for r in body["results"]["newsletters"]] == ["/this-week/birmingham_0107000/2026-04-27"]
    assert body["type_totals"]["newsletters"] == 94


def test_newsletters_are_a_default_and_dated_type() -> None:
    assert "newsletters" in search.DATED_TYPES


# --- the privacy filter (#5551); every name and address here is made up ---------------------------------------------


def _described(use, **changes: Any) -> str:
    conn = use(_Conn(rows=[{**ROW, **changes}]))
    out = asyncio.run(search_postgres.search_newsletters_pg("permit"))
    assert len(out) == 1 and "ts_headline" in conn.calls[-1][0]
    assert not {"title", "decision_statement"} & set(out[0].metadata)
    return out[0].description


def test_the_line_is_filtered_before_it_is_cut_and_marked(use) -> None:
    said = _described(
        use, title="Patio permit at 4127 Elmwood deferred", summary="Dana Quillfeather asked for more time.",
        decision_statement="The board deferred the patio permit for the home at 4127 Elmwood Drive.",
    )
    assert said == "Patio permit at (address removed) deferred. Dana Q. asked for more time."


def test_a_school_boards_line_gives_no_name_at_all(use) -> None:
    assert _described(use, title="Permit for Dana Quillfeather", body_name="Board of Education") == "Permit for [name]"


def test_the_query_reads_what_the_filter_needs() -> None:
    sql, _ = search_postgres.newsletter_matches_sql("permit")
    for part in ("i.title", "i.summary", "i.body_name", "d.decision_statement", "j.state_code", "j.jurisdiction_type"):
        assert part in sql, part
    assert "ts_headline" not in sql  # marked and cut only after the filter
