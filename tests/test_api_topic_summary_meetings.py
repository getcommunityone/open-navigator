"""GET /api/topics/{id}/summary-meetings (#3265): Open Publica meetings tied to a topic only by their summary.

The DB layer is mocked; rows are test stand-ins shaped like the topic_summary_link mart, not warehouse figures.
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

PATH = "/api/topics/{}/summary-meetings"

ROW = {
    "video_id": "openpublica:abc123",
    "event_title": "City Council Regular Meeting",
    "event_date": date(2026, 12, 3),
    "state_code": "AL",
    "state": "Alabama",
    "city": None,
    "jurisdiction_name": "Huntsville",
    "video_url": "https://archive.org/download/x/x.mp4",
    "evidence_passage": "approved a <mark>stormwater</mark> utility fee",
    "n_keyword_hits": 1,
}


class _Conn:
    def __init__(self, rows=None, total=0, error: Exception | None = None):
        self.rows = rows or []
        self.total = total
        self.error = error
        self.sql: list[str] = []

    async def fetchval(self, sql: str, *params: Any):
        self.sql.append(sql)
        if self.error:
            raise self.error
        return self.total

    async def fetch(self, sql: str, *params: Any):
        self.sql.append(sql)
        if "topic_summary_link" in sql:
            if self.error:
                raise self.error
            return self.rows
        return []  # meeting pages and Open Publica recordings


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
    def _get(conn: _Conn, params: dict[str, Any] | None = None) -> httpx.Response:
        async def pool():
            return _Pool(conn)

        monkeypatch.setattr(topics, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(topics.router)

        async def go():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.get(PATH.format(100001), params=params or {})

        return asyncio.run(go())

    return _get


def test_3265_summary_meetings_are_labelled_and_have_no_video_moment(get):
    r = get(_Conn(rows=[ROW], total=1), {"state": "al"})
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1
    item = body["items"][0]
    assert item["excerpt_source"] == "openpublica_summary"
    assert item["start_seconds"] is None
    assert "<mark>stormwater</mark>" in item["excerpt"]


def test_3265_reads_only_topic_summary_link(get):
    conn = _Conn(rows=[ROW], total=1)
    get(conn)
    link_sql = [s for s in conn.sql if "topic_summary_link" in s]
    assert link_sql, "the route reads topic_summary_link"
    assert not any("topic_transcript_link" in s for s in conn.sql)


def test_3265_missing_table_is_an_empty_list_not_an_error(get):
    r = get(_Conn(error=asyncpg.exceptions.UndefinedTableError("relation does not exist")))
    assert r.status_code == 200
    assert r.json() == {**r.json(), "total": 0, "items": []}


def test_3265_other_failures_are_503(get):
    r = get(_Conn(error=RuntimeError("boom")))
    assert r.status_code == 503
