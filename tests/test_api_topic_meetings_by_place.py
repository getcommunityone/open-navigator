"""GET /api/topics/{topic}/meetings-by-place (#1894): a topic's meetings in the governments of a clicked county.

The DB layer is mocked; rows are test stand-ins shaped like the marts, not warehouse figures.
"""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import topics

PATH = "/api/topics/{}/meetings-by-place"


class _Conn:
    def __init__(self, rows=None, error: Exception | None = None, pages=None):
        self.rows = rows or []
        self.error = error
        self.pages = pages or []
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        if "FROM event_meeting" in sql:
            return self.pages
        self.calls.append((sql, params))
        if self.error:
            raise self.error
        return self.rows


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *_):
        return None


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


@pytest.fixture
def get(monkeypatch):
    def _get(conn: _Conn, topic: str, params: dict[str, Any]) -> httpx.Response:
        async def pool():
            return _Pool(conn)

        monkeypatch.setattr(topics, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(topics.router)

        async def go():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.get(PATH.format(topic), params=params)

        return asyncio.run(go())

    return _get


def _row(vid: str, **kw: Any) -> dict[str, Any]:
    base = dict(
        video_id=vid, video_url=f"https://www.youtube.com/watch?v={vid}", meeting_title="Council meeting",
        meeting_date=date(2026, 5, 7), jurisdiction_id="town_1", jurisdiction_name="Townsville",
        start_seconds=120.9, evidence="a <mark>data</mark> <mark>center</mark> on Main Street", total_meetings=2,
    )
    base.update(kw)
    return base


def test_items_one_row_per_meeting_with_snippet_and_moment_link(get):
    conn = _Conn([_row("v1"), _row("v2", start_seconds=None, meeting_date=None, total_meetings=2)], pages=[{"video_id": "v1", "event_meeting_id": "em9"}])
    r = get(conn, "data-centers", {"state": "va", "jurisdiction_ids": "town_1,county_2"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["available"] is True and body["total"] == 2 and body["state_code"] == "VA"
    assert [i["meeting_id"] for i in body["items"]] == ["v1", "v2"]
    assert body["items"][0]["url"] == "/meetings/em9?t=120"
    assert body["items"][1]["url"] == "https://www.youtube.com/watch?v=v2"
    assert body["items"][0]["meeting_date"] == "2026-05-07" and body["items"][1]["meeting_date"] is None
    assert "<mark>data</mark>" in body["items"][0]["snippet"]
    sql, params = conn.calls[0]
    assert "DISTINCT ON (m.video_id)" in sql and "data_center_meeting_mention" in sql
    assert params == ("VA", ["town_1", "county_2"], 20)


def test_ids_are_capped_deduped_and_limit_validated(get):
    ids = ",".join(f"j{i}" for i in range(80)) + ",j0, ,"
    conn = _Conn([])
    r = get(conn, "data-centers", {"state": "VA", "jurisdiction_ids": ids, "limit": 5})
    assert r.status_code == 200
    assert len(conn.calls[0][1][1]) == topics.MAX_PLACE_IDS and conn.calls[0][1][2] == 5
    assert r.json()["total"] == 0 and r.json()["items"] == [] and r.json()["available"] is True
    assert get(_Conn(), "data-centers", {"state": "VA", "jurisdiction_ids": "a", "limit": 51}).status_code == 422


def test_no_ids_is_empty_without_a_query(get):
    conn = _Conn()
    r = get(conn, "data-centers", {"state": "VA", "jurisdiction_ids": " , "})
    assert r.status_code == 200 and r.json()["items"] == [] and conn.calls == []


def test_curated_topic_reads_topic_transcript_link(get):
    conn = _Conn([_row("v1", start_seconds=None, total_meetings=1)])
    r = get(conn, "100018", {"state": "VA", "jurisdiction_ids": "town_1"})
    assert r.status_code == 200
    sql, params = conn.calls[0]
    assert "topic_transcript_link" in sql and params == (100018, "VA", ["town_1"], 20)
    assert "JOIN meeting_video_jurisdiction v ON v.video_id = l.video_id" in sql


def test_curated_topic_falls_back_to_name_match_when_the_join_table_is_unpublished(get):
    class _Once(_Conn):
        async def fetch(self, sql, *params):
            if "meeting_video_jurisdiction" in sql:
                self.calls.append((sql, params))
                raise asyncpg.exceptions.UndefinedTableError("no meeting_video_jurisdiction")
            return await super().fetch(sql, *params)

    conn = _Once([_row("v1", total_meetings=1)])
    r = get(conn, "100018", {"state": "VA", "jurisdiction_ids": "town_1"})
    assert r.status_code == 200 and r.json()["available"] is True and r.json()["total"] == 1
    assert len(conn.calls) == 2 and "meeting_video_jurisdiction" not in conn.calls[1][0]


def test_unknown_topic_is_404(get):
    assert get(_Conn(), "nope", {"state": "VA", "jurisdiction_ids": "a"}).status_code == 404


def test_missing_table_is_unavailable_not_empty(get):
    r = get(_Conn(error=asyncpg.exceptions.UndefinedTableError("no table")), "data-centers", {"state": "VA", "jurisdiction_ids": "a"})
    assert r.status_code == 200 and r.json()["available"] is False and r.json()["items"] == []


def test_other_db_failure_is_503(get):
    r = get(_Conn(error=RuntimeError("boom")), "data-centers", {"state": "VA", "jurisdiction_ids": "a"})
    assert r.status_code == 503


def test_private_names_in_the_snippet_are_shortened(get, monkeypatch):
    async def fake(payload, fields, **kw):
        assert "snippet" in fields and "meeting_title" in fields and kw["state_code"] == "VA"
        for i in payload.items:
            i.snippet = i.snippet.replace("Jane Doe", "Jane D.")
        return payload

    monkeypatch.setattr(topics, "redact_response", fake)
    r = get(_Conn([_row("v1", evidence="said Jane Doe about the <mark>data center</mark>", total_meetings=1)]), "data-centers",
            {"state": "VA", "jurisdiction_ids": "town_1"})
    assert "Jane D." in r.json()["items"][0]["snippet"] and "Jane Doe" not in r.json()["items"][0]["snippet"]
