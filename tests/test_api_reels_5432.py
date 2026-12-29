"""GET /api/reels (#5432). The DB layer is mocked: the rows are test stand-ins."""

from __future__ import annotations

import asyncio
from datetime import date
from decimal import Decimal
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api import privacy_redaction
from api.content_safety import safe_sql
from api.routes import reels

SAFE = safe_sql("c.headline", "c.body_name", "c.jurisdiction_name", "c.outcome")


def _row(decision_id: str = "d1", **over: Any) -> dict[str, Any]:
    return {
        "event_decision_id": decision_id, "event_meeting_id": 7, "video_id": "abcdefghijk",
        "window_start_seconds": Decimal("12.500"), "clip_end_seconds": Decimal("72.500"),
        "headline": "Council approves sidewalk repairs", "jurisdiction_name": "Testville", "state_code": "AL",
        "state": "Alabama", "body_name": "City Council", "meeting_date": date(2026, 12, 1), "jurisdiction_id": "testville_0100000",
        "outcome": "Approved", "vote_yes": 5, "vote_no": 0, "decision_statement": None, **over,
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
        self.calls.append((sql, params))
        return self.total

    async def fetchrow(self, sql, *params):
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


def test_default_order_shows_one_clip_from_each_meeting_first(monkeypatch) -> None:
    conn = _Conn([_row()], total=9)
    body = _get(monkeypatch, conn).json()
    (count_sql, count_params), (sql, params) = conn.calls
    assert "ORDER BY c.meeting_clip_number, c.meeting_date DESC NULLS LAST, c.event_decision_id" in sql
    assert "decision_clip_topic" not in sql + count_sql
    assert SAFE in sql and SAFE in count_sql
    assert params == (12, 0) and count_params == ()
    assert body == {
        "items": [
            {
                "event_decision_id": "d1", "event_meeting_id": 7, "video_id": "abcdefghijk", "start_seconds": 12.5,
                "end_seconds": 72.5, "headline": "Council approves sidewalk repairs", "jurisdiction_name": "Testville",
                "state_code": "AL", "state": "Alabama", "body_name": "City Council", "meeting_date": "2026-12-01",
                "jurisdiction_id": "testville_0100000", "outcome": "Approved", "vote_yes": 5, "vote_no": 0,
                "matched_text": None,
            }
        ],
        "total": 9, "topic": None, "place": None, "theme": None, "state": None, "meeting": None, "q": None,
        "limit": 12, "offset": 0,
    }  # fmt: skip


def test_a_topic_joins_the_clip_topics_on_its_integer_id(monkeypatch) -> None:
    conn = _Conn([_row(meeting_date=None)], total=22, topic={"topic_id": 100018, "query_id": "homelessness"})
    body = _get(monkeypatch, conn, topic="homelessness", limit=3, offset=6).json()
    (count_sql, count_params), (sql, params) = conn.calls
    assert "JOIN decision_clip_topic t" in sql and "JOIN decision_clip_topic t" in count_sql
    assert "ORDER BY c.meeting_date DESC NULLS LAST, c.meeting_clip_number, c.event_decision_id" in sql
    assert SAFE in sql and SAFE in count_sql
    assert params == (100018, 3, 6) and count_params == (100018,)
    assert (body["topic"], body["total"], body["limit"], body["offset"]) == ("homelessness", 22, 3, 6)
    assert body["items"][0]["meeting_date"] is None


def test_a_theme_filters_the_clips_and_their_count(monkeypatch) -> None:
    conn = _Conn([_row()], total=4)
    body = _get(monkeypatch, conn, theme="Zoning and Land Use", limit=3).json()
    (count_sql, count_params), (sql, params) = conn.calls
    for q in (count_sql, sql):
        assert reels.THEME_JOIN in q and "d.primary_theme = $1::text" in q and SAFE in q
    assert params == ("Zoning and Land Use", 3, 0) and count_params == ("Zoning and Land Use",)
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
    """#5543. The street is made up; the sentence is read for the filter and never served."""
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
    assert "ORDER BY c.meeting_date DESC NULLS LAST, c.meeting_clip_number, c.event_decision_id LIMIT $2 OFFSET $3" in sql
    assert "decision_clip_topic" not in sql and "mobile_0150000" not in sql + count_sql
    assert SAFE in sql and SAFE in count_sql
    assert params == ("mobile_0150000", 2, 0) and count_params == ("mobile_0150000",)
    assert (body["place"], body["topic"], body["total"]) == ("mobile_0150000", None, 413)


def test_a_place_and_a_topic_both_apply(monkeypatch) -> None:
    conn = _Conn(total=0, topic={"topic_id": 100018, "query_id": "homelessness"})
    r = _get(monkeypatch, conn, place="nowhere_0000000", topic="100018")
    (count_sql, count_params), (sql, params) = conn.calls
    for text in (sql, count_sql):
        assert "t.topic_id = $1::int" in text and "c.jurisdiction_id = $2::text" in text
    assert "LIMIT $3 OFFSET $4" in sql
    assert params == (100018, "nowhere_0000000", 12, 0) and count_params == (100018, "nowhere_0000000")
    assert r.status_code == 200
    assert (r.json()["items"], r.json()["total"], r.json()["topic"], r.json()["place"]) == (
        [], 0, "homelessness", "nowhere_0000000",
    )  # fmt: skip


@pytest.mark.parametrize("place", ["", "x" * 121])
def test_an_empty_or_long_place_is_rejected(monkeypatch, place) -> None:
    conn = _Conn()
    assert _get(monkeypatch, conn, place=place).status_code == 422
    assert conn.calls == []
