"""GET /api/topics/{topic}/counted-meetings (#1292): the meetings behind the Overview's meetings count.

No warehouse: a fake pool. Rows are test-only stand-ins.
"""

from __future__ import annotations

import asyncio
import datetime as dt
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import topic_counted_meetings as tcm
from api.routes import topics


class _Conn:
    def __init__(self, topic_id=7, rows=None, total=0, missing=None):
        self.topic_id = topic_id
        self.rows = rows or []
        self.total = total
        self.missing = missing  # the relation name to raise UndefinedTableError for
        self.calls: list[tuple[str, tuple]] = []

    def _check(self, sql: str):
        if self.missing and self.missing in sql:
            raise asyncpg.exceptions.UndefinedTableError(f'relation "{self.missing}" does not exist')

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if "civicsearch_topic" in sql:
            return [{"topic_id": self.topic_id, "query_id": "t", "keyword_stats": None, "source": "curated"}] if self.topic_id else []
        self._check(sql)
        return self.rows

    async def fetchval(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        self._check(sql)
        return self.total


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *a):
        return False


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


def _get(monkeypatch, conn: _Conn, path="/api/topics/data-centers/counted-meetings", params=None) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(tcm, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(tcm.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(path, params=params or {})

    return asyncio.run(go())


ROW = {
    "video_id": "vid-1",
    "title": "Test council meeting",
    "meeting_date": dt.date(2026, 3, 2),
    "jurisdiction_name": "Testville",
    "state_code": "ZZ",
}


def test_total_and_rows_for_a_state(monkeypatch):
    conn = _Conn(rows=[ROW, {**ROW, "video_id": "vid-2", "title": None}], total=2)
    r = _get(monkeypatch, conn, params={"state": "zz", "limit": 10, "offset": 5})
    assert r.status_code == 200
    d = r.json()
    assert d["available"] is True and d["total"] == 2 and d["state_code"] == "ZZ"
    assert d["items"][0] == {
        "video_id": "vid-1",
        "title": "Test council meeting",
        "date": "2026-03-02",
        "jurisdiction_name": "Testville",
        "state_code": "ZZ",
    }
    assert d["items"][1]["title"] is None
    count_call = next(c for c in conn.calls if c[0] == tcm.COUNT_SQL)
    assert count_call[1] == (7, "ZZ")
    list_call = next(c for c in conn.calls if c[0] == tcm.LIST_SQL)
    assert list_call[1] == (7, "ZZ", 10, 5)


def test_national_is_every_meeting_with_a_state(monkeypatch):
    conn = _Conn(total=0)
    d = _get(monkeypatch, conn).json()
    assert d["total"] == 0 and d["items"] == []
    assert next(c for c in conn.calls if c[0] == tcm.COUNT_SQL)[1] == (7, None)


def test_the_count_reads_the_rows_caption_facts_sums():
    # caption-facts' meetings for a nation or state is sum(topic_meeting_year.meetings) over rows with a state, and
    # topic_meeting_year aggregates topic_meeting (dbt test assert_topic_meeting_adds_up_to_topic_meeting_year).
    assert "m.state_code IS NOT NULL" in topics._TOPIC_STATES_YOY_SQL
    assert "($2::text IS NULL OR m.state_code = $2::text)" in topics._TOPIC_STATES_YOY_SQL
    for sql in (tcm.COUNT_SQL, tcm.LIST_SQL, tcm.LIST_NO_TITLE_SQL):
        assert "FROM topic_meeting m" in sql
        assert "m.state_code IS NOT NULL" in sql
        assert "($2::text IS NULL OR m.state_code = $2::text)" in sql


def test_unknown_topic_is_404(monkeypatch):
    assert _get(monkeypatch, _Conn(topic_id=None)).status_code == 404


def test_not_published_is_unavailable_never_zero(monkeypatch):
    d = _get(monkeypatch, _Conn(missing="topic_meeting m")).json()
    assert d["available"] is False and d["total"] is None and d["items"] == []


def test_without_titles_the_list_still_loads(monkeypatch):
    conn = _Conn(rows=[{**ROW, "title": None}], total=1, missing="topic_transcript_link")
    d = _get(monkeypatch, conn).json()
    assert d["available"] is True and d["total"] == 1 and d["items"][0]["title"] is None
    assert any(c[0] == tcm.LIST_NO_TITLE_SQL for c in conn.calls)


def test_a_private_name_in_a_title_is_shortened(monkeypatch):
    row = {**ROW, "title": "Public hearing: Mr. Johnathan Pemberton of 4127 Elmwood Street"}
    title = _get(monkeypatch, _Conn(rows=[row], total=1)).json()["items"][0]["title"]
    assert "Pemberton" not in title and "4127" not in title


def test_limit_is_capped(monkeypatch):
    assert _get(monkeypatch, _Conn(), params={"limit": 101}).status_code == 422


def test_caption_facts_says_when_its_count_is_the_listed_one():
    from api.routes.topic_caption_facts import meetings_listed

    tmy = [{"state_code": "ZZ", "meetings": 3, "from_topic_meeting_year": True}]
    fallback = [{"state_code": "ZZ", "meetings": 3}]  # topic_transcript_link / browse marts: no flag
    assert meetings_listed(None, 3, True, tmy) is True
    assert meetings_listed("Testville", 3, True, tmy) is False  # a city counts from another source
    assert meetings_listed(None, 3, False, tmy) is False  # data centers without v4: the mention set
    assert meetings_listed(None, 3, True, fallback) is False  # fell back: the list would not add up
    assert meetings_listed(None, None, True, tmy) is False
    assert meetings_listed(None, 0, True, []) is False
