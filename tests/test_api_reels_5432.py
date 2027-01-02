"""GET /api/reels (#5432). The DB layer is mocked: the rows are test stand-ins."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api import privacy_redaction
from api.content_safety import safe_sql
from api.routes import reel_map, reels

SAFE = safe_sql("c.headline", "c.body_name", "c.jurisdiction_name", "c.outcome")
#: What is bound when the reader asks for no ``kinds``.
DECISIONS = ["decision"]


def _row(decision_id: str = "d1", **over: Any) -> dict[str, Any]:
    return {
        "reel_id": decision_id, "kind": "decision", "topics": None, "topic_mentions": None, "matched_phrases": None,
        "event_decision_id": decision_id, "event_meeting_id": 7, "video_id": "abcdefghijk",
        "window_start_seconds": Decimal("12.500"), "clip_end_seconds": Decimal("72.500"),
        "headline": "Council approves sidewalk repairs", "jurisdiction_name": "Testville", "state_code": "AL",
        "state": "Alabama", "body_name": "City Council", "meeting_date": date(2026, 12, 1), "jurisdiction_id": "testville_0100000",
        "outcome": "Approved", "vote_yes": 5, "vote_no": 0, "decision_statement": None, "primary_theme": None, **over,
    }  # fmt: skip


class _Conn:
    def __init__(self, rows=(), total=0, topic=None, fail=False) -> None:
        self.rows, self.total, self.topic, self.fail = list(rows), total, topic, fail
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql, *params):
        if self.fail:
            raise RuntimeError("down")
        self.calls.append((sql, params))
        return self.rows

    async def fetchval(self, sql, *params):
        # The oldest meeting among a place's clips is its own question (#5833); these tests are about the count and the list.
        if "min(c.meeting_date)" in sql:
            return None
        self.calls.append((sql, params))
        return self.total

    async def fetchrow(self, sql, *params):
        if "min(c.meeting_date)" in sql:
            self.calls.append((sql, params))
            return {"total": self.total, "first_date": None}
        return self.topic

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    def acquire(self):
        return self


@pytest.fixture(autouse=True)
def _no_officials_load(monkeypatch):
    async def loaded():
        return None

    monkeypatch.setattr(privacy_redaction, "ensure_officials", loaded)


def _get(monkeypatch, conn: _Conn, **params: Any) -> httpx.Response:
    async def pool():
        return conn

    monkeypatch.setattr(reels, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(reels.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/reels", params=params)

    return asyncio.run(go())


def test_a_list_with_topic_clips_opens_on_the_decisions_5761(monkeypatch) -> None:
    """Every page asks for both kinds: decisions come first, and a reader's own choice keeps its newest-first order."""
    conn = _Conn([_row()], total=9)
    _get(monkeypatch, conn, kinds="decision,topic")
    assert "ORDER BY (c.kind <> 'decision'), c.meeting_clip_number, c.meeting_date DESC NULLS LAST, c.reel_id" in conn.calls[1][0]
    conn = _Conn([_row()], total=9)
    _get(monkeypatch, conn, kinds="decision,topic", place="testville_0100000")
    assert "<> 'decision')" not in conn.calls[1][0].split("ORDER BY")[1]


def test_default_order_shows_one_clip_from_each_meeting_first(monkeypatch) -> None:
    conn = _Conn([_row()], total=9)
    body = _get(monkeypatch, conn).json()
    (count_sql, count_params), (sql, params) = conn.calls
    assert "ORDER BY c.meeting_clip_number, c.meeting_date DESC NULLS LAST, c.reel_id" in sql
    assert "FROM reel c" in sql and "FROM reel c" in count_sql and "JOIN reel_topic t" not in sql + count_sql
    assert SAFE in sql and SAFE in count_sql
    assert params == (DECISIONS, 12, 0) and count_params == (DECISIONS,)
    assert body == {
        "items": [
            {
                "event_decision_id": "d1", "event_meeting_id": 7, "video_id": "abcdefghijk", "player": "youtube",
                "media_url": None, "media_offset_seconds": None, "platform_meeting_id": None, "start_seconds": 12.5, "end_seconds": 72.5, "discussion_end_seconds": None,
                "headline": "Council approves sidewalk repairs", "jurisdiction_name": "Testville",
                "state_code": "AL", "state": "Alabama", "body_name": "City Council", "meeting_date": "2026-12-01",
                "jurisdiction_id": "testville_0100000", "outcome": "Approved", "vote_yes": 5, "vote_no": 0,
                "theme": None, "summary": None, "matched_text": None, "reel_id": "d1", "kind": "decision", "topics": [],
                "topic_mentions": None, "matched_phrases": [],
                "viral_category": None, "viral_view_count": None, "viral_source_url": None, "viral_checked_date": None,
                "pair_id": None, "side": None, "side_label": None, "decided_date": None,
            }
        ],
        "total": 9, "first_meeting_date": None, "topic": None, "place": None, "theme": None, "state": None, "meeting": None, "q": None,
        "matched_scope": None, "limit": 12, "offset": 0, "kinds": DECISIONS,
    }  # fmt: skip


def test_a_clip_says_when_its_discussion_ends(monkeypatch) -> None:
    """#5949: read through the row's JSON (text there), so a table built before the column gives null, not an error."""
    conn = _Conn([_row(discussion_end_seconds="399.500"), _row("d2", discussion_end_seconds=None)], total=2)
    first, second = _get(monkeypatch, conn).json()["items"]
    assert (first["end_seconds"], first["discussion_end_seconds"]) == (72.5, 399.5)
    assert second["discussion_end_seconds"] is None
    assert "to_jsonb(c) ->> 'discussion_end_seconds' AS discussion_end_seconds" in conn.calls[1][0]


def test_a_topic_joins_the_clip_topics_on_its_integer_id(monkeypatch) -> None:
    conn = _Conn([_row(meeting_date=None)], total=22, topic={"topic_id": 100018, "query_id": "homelessness"})
    body = _get(monkeypatch, conn, topic="homelessness", limit=3, offset=6).json()
    (count_sql, count_params), (sql, params) = conn.calls
    joined = "JOIN reel_topic t ON t.reel_id = c.reel_id"
    assert joined in sql and joined in count_sql
    assert "ORDER BY c.meeting_date DESC NULLS LAST, c.meeting_clip_number, c.reel_id" in sql
    assert SAFE in sql and SAFE in count_sql
    assert params == (100018, DECISIONS, 3, 6) and count_params == (100018, DECISIONS)
    assert (body["topic"], body["total"], body["limit"], body["offset"]) == ("homelessness", 22, 3, 6)
    assert body["items"][0]["meeting_date"] is None


def test_a_theme_filters_the_clips_and_their_count(monkeypatch) -> None:
    conn = _Conn([_row()], total=4)
    body = _get(monkeypatch, conn, theme="Zoning and Land Use", limit=3).json()
    (count_sql, count_params), (sql, params) = conn.calls
    for q in (count_sql, sql):
        assert reels.THEME_JOIN in q and "d.primary_theme = $1::text" in q and SAFE in q
    assert params == ("Zoning and Land Use", DECISIONS, 3, 0) and count_params == ("Zoning and Land Use", DECISIONS)
    assert body["total"] == 4


def test_a_topic_without_clips_is_empty_not_an_error(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(topic={"topic_id": 100001, "query_id": "quiet-topic"}), topic="100001")
    assert r.status_code == 200
    assert (r.json()["items"], r.json()["total"], r.json()["topic"]) == ([], 0, "quiet-topic")


def test_an_unknown_topic_is_404_and_reads_no_clips(monkeypatch) -> None:
    conn = _Conn([_row()], total=1)
    assert _get(monkeypatch, conn, topic="no-such-topic").status_code == 404
    assert conn.calls == []


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 61}, {"offset": -1}])
def test_paging_bounds(monkeypatch, params) -> None:
    conn = _Conn()
    assert _get(monkeypatch, conn, **params).status_code == 422
    assert conn.calls == []


def test_an_unsafe_headline_is_left_out_of_items_and_total(monkeypatch) -> None:
    conn = _Conn([_row("bad", headline="Strip club opening"), _row("good")], total=2)
    body = _get(monkeypatch, conn).json()
    assert [i["event_decision_id"] for i in body["items"]] == ["good"]
    assert body["total"] == 1


def test_a_residents_name_in_a_headline_is_shortened(monkeypatch) -> None:
    conn = _Conn([_row(headline="Variance granted to John Smith for a fence")], total=1)
    headline = _get(monkeypatch, conn).json()["items"][0]["headline"]
    assert "John Smith" not in headline and "John S." in headline


def test_a_headline_loses_the_home_address_only_its_sentence_reveals(monkeypatch) -> None:
    """#5543. The street is made up; the sentence is served without the address (#5590), never as it was recorded."""
    said = "The permit for the house at 4127 Elmwood Road was deferred for two weeks."
    conn = _Conn([_row(headline="Patio permit at 4127 Elmwood deferred two weeks", decision_statement=said)], total=1)
    r = _get(monkeypatch, conn)
    assert r.json()["items"][0]["headline"] == "Patio permit at (address removed) deferred two weeks"
    assert "4127" not in r.text and "decision_statement" not in r.text
    assert any("AS decision_statement" in sql for sql, _ in conn.calls)


def test_a_failed_query_is_unavailable_never_empty(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(fail=True)).status_code == 503


def test_missing_outcome_votes_and_place_stay_null(monkeypatch) -> None:
    conn = _Conn([_row(jurisdiction_id=None, outcome=None, vote_yes=None, vote_no=None)], total=1)
    item = _get(monkeypatch, conn).json()["items"][0]
    assert [item[k] for k in ("jurisdiction_id", "outcome", "vote_yes", "vote_no")] == [None] * 4


def test_a_place_filters_by_its_id_newest_meeting_first(monkeypatch) -> None:
    conn = _Conn([_row()], total=413)
    body = _get(monkeypatch, conn, place="mobile_0150000", limit=2).json()
    (count_sql, count_params), (sql, params) = conn.calls
    assert "c.jurisdiction_id = $1::text" in sql and "c.jurisdiction_id = $1::text" in count_sql
    assert "ORDER BY c.meeting_date DESC NULLS LAST, c.meeting_clip_number, c.reel_id LIMIT $3 OFFSET $4" in sql
    assert "JOIN reel_topic t" not in sql and "mobile_0150000" not in sql + count_sql
    assert SAFE in sql and SAFE in count_sql
    assert params == ("mobile_0150000", DECISIONS, 2, 0) and count_params == ("mobile_0150000", DECISIONS)
    assert (body["place"], body["topic"], body["total"]) == ("mobile_0150000", None, 413)


def test_a_place_and_a_topic_both_apply(monkeypatch) -> None:
    conn = _Conn(total=0, topic={"topic_id": 100018, "query_id": "homelessness"})
    r = _get(monkeypatch, conn, place="nowhere_0000000", topic="100018")
    (count_sql, count_params), (sql, params) = conn.calls
    for text in (sql, count_sql):
        assert "t.topic_id = $1::int" in text and "c.jurisdiction_id = $2::text" in text
    assert "LIMIT $4 OFFSET $5" in sql
    assert params == (100018, "nowhere_0000000", DECISIONS, 12, 0)
    assert count_params == (100018, "nowhere_0000000", DECISIONS)
    assert r.status_code == 200
    assert (r.json()["items"], r.json()["total"], r.json()["topic"], r.json()["place"]) == (
        [], 0, "homelessness", "nowhere_0000000",
    )  # fmt: skip


@pytest.mark.parametrize("place", ["", "x" * 121])
def test_an_empty_or_long_place_is_rejected(monkeypatch, place) -> None:
    conn = _Conn()
    assert _get(monkeypatch, conn, place=place).status_code == 422
    assert conn.calls == []


@pytest.mark.parametrize(
    ("param", "geoid", "col"),
    [
        ("block", "011250101001002", "block_geoid"),
        ("block_group", "011250101001", "block_group_geoid"),
        ("tract", "01125010100", "tract_geoid"),
    ],
)
def test_census_geo_filters_exclude_private_homes_and_bind_geoid(monkeypatch, param, geoid, col) -> None:
    conn = _Conn([_row()], total=3)
    body = _get(monkeypatch, conn, **{param: geoid, "limit": 5}).json()
    (count_sql, count_params), (sql, params) = conn.calls
    for q in (count_sql, sql):
        assert "EXISTS (SELECT 1 FROM meeting_place_tract mpt" in q
        assert "NOT mpt.is_private_home" in q
        assert f"mpt.{col} = $1::text" in q
        assert geoid not in q
        assert SAFE in q
    assert count_params == (geoid, DECISIONS) and params == (geoid, DECISIONS, 5, 0)
    assert body["matched_scope"] == param and body["total"] == 3


def test_block_fallback_widens_through_block_group_tract_and_place(monkeypatch) -> None:
    class _StepConn(_Conn):
        def __init__(self, counts_by_param: dict[str, int]) -> None:
            super().__init__([_row()], total=0)
            self.counts_by_param = counts_by_param

        async def fetchval(self, sql, *params):
            self.calls.append((sql, params))
            return self.counts_by_param.get(params[0], 0)

    # Empty on block and block_group, matches on tract.
    conn = _StepConn({"01125010100": 2})
    body = _get(monkeypatch, conn, block="011250101001002", place="testville_0100000", fallback=True).json()
    assert body["matched_scope"] == "tract" and body["total"] == 2
    assert [p for _, p in conn.calls] == [
        ("011250101001002", DECISIONS),
        ("011250101001", DECISIONS),
        ("01125010100", DECISIONS),
        ("01125010100", DECISIONS, 12, 0),
    ]

    # Empty on every Census level, falls back to place (town).
    conn2 = _StepConn({"testville_0100000": 7})
    body2 = _get(monkeypatch, conn2, block="011250101001002", place="testville_0100000", fallback=True).json()
    assert body2["matched_scope"] == "place" and body2["total"] == 7
    assert [p for _, p in conn2.calls] == [
        ("011250101001002", DECISIONS),
        ("011250101001", DECISIONS),
        ("01125010100", DECISIONS),
        ("testville_0100000", DECISIONS),
        ("testville_0100000", DECISIONS, 12, 0),
    ]

    # Empty everywhere -> empty list and matched_scope is None.
    conn3 = _StepConn({})
    body3 = _get(monkeypatch, conn3, block="011250101001002", fallback=True).json()
    assert (body3["items"], body3["total"], body3["matched_scope"]) == ([], 0, None)


@pytest.mark.parametrize(
    "params",
    [
        {"block": "12345"},
        {"block": "01125010100100x"},
        {"block_group": "01125010100"},
        {"tract": "011250101001"},
        {"block": "011250101001002", "tract": "01125010100"},
        {"block_group": "011250101001", "tract": "01125010100"},
    ],
)
def test_invalid_or_conflicting_census_geo_params_are_rejected(monkeypatch, params) -> None:
    conn = _Conn()
    assert _get(monkeypatch, conn, **params).status_code == 422
    assert conn.calls == []


def test_census_geoids_are_never_placed_on_trace_spans(monkeypatch) -> None:
    recorded: list[tuple[str, Any]] = []

    class _Span:
        def set_attribute(self, key: str, value: Any) -> None:
            recorded.append((key, value))

        def record_exception(self, exc: Exception) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    class _Tracer:
        def start_as_current_span(self, _name: str):
            return _Span()

    monkeypatch.setattr(reels, "tracer", _Tracer())
    conn = _Conn([_row()], total=1)
    r = _get(monkeypatch, conn, block="011250101001002")
    assert r.status_code == 200
    assert all("011250101001002" not in str(v) for _, v in recorded)
    assert ("reels.geo_scope", "block") in recorded


@pytest.mark.parametrize("clip_start, start", [("30.250", 30.25), ("0.000", 0.0), (None, 12.5)])
def test_a_clip_starts_where_the_table_says_or_at_the_window_before_it_does(monkeypatch, clip_start, start) -> None:
    """#5591: the column and the code don't arrive at the same moment, so a table without it still plays."""
    conn = _Conn([_row(clip_start_seconds=clip_start)], total=1)
    assert _get(monkeypatch, conn).json()["items"][0]["start_seconds"] == start
    sql = conn.calls[1][0]
    # Read through the row's JSON: naming the column itself fails on a table that lacks it.
    assert "to_jsonb(c) ->> 'clip_start_seconds'" in sql and "c.clip_start_seconds" not in sql


def test_a_places_first_page_says_when_its_oldest_clip_met_5833(monkeypatch) -> None:
    class _DatedConn(_Conn):
        async def fetchval(self, sql, *params):
            self.calls.append((sql, params))
            return date(2025, 1, 27) if "min(c.meeting_date)" in sql else self.total

        async def fetchrow(self, sql, *params):
            if "min(c.meeting_date)" in sql:
                self.calls.append((sql, params))
                return {"total": self.total, "first_date": date(2025, 1, 27)}
            return self.topic

    conn = _DatedConn([_row()], total=163)
    body = _get(monkeypatch, conn, place="testville_0100000").json()
    assert (body["total"], body["first_meeting_date"]) == (163, "2025-01-27")
    asked = [sql for sql, _ in conn.calls if "min(c.meeting_date)" in sql]
    assert len(asked) == 1 and "c.jurisdiction_id = $1::text" in asked[0]
    assert _get(monkeypatch, _DatedConn([_row()], total=163)).json()["first_meeting_date"] is None
    assert _get(monkeypatch, _DatedConn([_row()], total=163), place="testville_0100000", offset=12).json()["first_meeting_date"] is None


class _CappedPool(_Conn):
    """A pool with one connection. Like asyncpg's, it makes whoever asks for another wait with no time limit."""

    def __init__(self, *args: Any, **kw: Any) -> None:
        super().__init__(*args, **kw)
        self.free = asyncio.Semaphore(1)

    async def fetchrow(self, sql, *params):
        return self.topic

    @asynccontextmanager
    async def acquire(self):
        async with self.free:
            await asyncio.sleep(0)
            yield self


@pytest.mark.parametrize(
    ("path", "params"),
    [
        ("", {}),
        ("", {"topic": "zoning", "place": "testville_0100000"}),
        ("", {"q": "sidewalk"}),
        ("", {"kinds": "viral", "viral_category": "humor_unusual", "topic": "zoning"}),
        ("", {"block": "011250101001002", "fallback": "true"}),
        ("/overview", {}),
        ("/meetings/7", {}),
        ("/towns/testville_0100000", {}),
    ],
)
def test_no_reels_route_waits_for_a_connection_while_holding_one_5947(monkeypatch, path, params) -> None:
    """20 such requests at once held all 20 connections and each waited for another: the whole API stopped."""
    topic = {"query_id": "zoning", "topic_id": 1, "meetings": 0, "first_date": None, "latest_date": None, "total": 0}

    async def go() -> list[int]:
        pool = _CappedPool([], total=0, topic=topic)

        async def get_pool():
            return pool

        monkeypatch.setattr(reels, "get_db_pool", get_pool)
        monkeypatch.setattr(reel_map, "get_db_pool", get_pool)
        app = FastAPI()
        app.include_router(reels.router, prefix="/api")
        app.include_router(reel_map.router, prefix="/api")
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            asked = [c.get(f"/api/reels{path}", params=params) for _ in range(3)]
            return [r.status_code for r in await asyncio.wait_for(asyncio.gather(*asked), 5)]

    assert set(asyncio.run(go())) <= {200, 404}  # answered, and never stuck


def test_a_readers_own_list_of_places_is_never_stored_5947(monkeypatch) -> None:
    conn = _Conn([_row()], total=1)
    assert _get(monkeypatch, conn, place=["a_1", "b_2"]).headers["cache-control"] == "no-store"
    assert "cache-control" not in _get(monkeypatch, conn, place="a_1").headers
    viral = {"kinds": "viral", "viral_category": "humor_unusual"}
    assert _get(monkeypatch, conn, place=["a_1", "b_2"], **viral).headers["cache-control"] == "no-store"
    assert "cache-control" not in _get(monkeypatch, conn, **viral).headers
