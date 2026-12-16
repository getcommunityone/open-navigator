"""GET /api/topics/{topic}/meetings-by-reading (#1292): the meetings behind a "Who spoke" bar.

No warehouse: a fake pool. Rows are test-only stand-ins.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import re
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api import topic_readings as readings
from api.routes import topic_reading_meetings as trm
from api.routes.topic_caption_facts import (
    DATA_CENTERS_TOPIC_ID,
    build_lean_sql,
    build_v4_lean_sql,
)
from api.topic_readings import PropositionChoice, TopicSide


class _Conn:
    def __init__(self, topic_id=7, rows=None, total=0, missing=False):
        self.topic_id = topic_id
        self.rows = rows or []
        self.total = total
        self.missing = missing
        self.calls: list[tuple[str, tuple]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if "civicsearch_topic" in sql:
            return [{"topic_id": self.topic_id, "query_id": "t", "keyword_stats": None, "source": "curated"}] if self.topic_id else []
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("topic_meeting_lean")
        return self.rows

    async def fetchval(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("topic_meeting_lean")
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


def _get(monkeypatch, conn: _Conn, params: dict, choice: PropositionChoice | None = None, topic: str = "7") -> httpx.Response:
    async def pool():
        return _Pool(conn)

    async def resolve(_conn, _topic_id, _requested, **_kw):
        return choice

    monkeypatch.setattr(trm, "get_db_pool", pool)
    monkeypatch.setattr(readings, "resolve_proposition", resolve)
    app = FastAPI()
    app.include_router(trm.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(f"/api/topics/{topic}/meetings-by-reading", params=params)

    return asyncio.run(go())


def _row(**kw) -> dict:
    base = {
        "video_id": "vid1", "title": "Regular meeting", "meeting_date": dt.date(2026, 3, 3),
        "jurisdiction_name": "Testville", "state_code": "ZZ",
    }
    base.update(kw)
    return base


@pytest.mark.parametrize("reading", ["against", "for", "split", "silent"])
def test_v1_reading_uses_the_caption_facts_fragment(reading: str) -> None:
    """The list filters on exactly the fragment caption-facts counts public_<reading>_meetings with."""
    lean_sql, _ = build_lean_sql(7, "ZZ", None)
    frag = trm.V1_READING_SQL[reading]
    if reading == "against":
        assert "count(*) FILTER (WHERE l.public_against)::int AS public_against_meetings" in lean_sql
    else:
        assert f"count(*) FILTER (WHERE {frag})::int AS public_{reading}_meetings" in lean_sql
    list_sql, count_sql, params = trm.build_v1_sql(7, reading, "ZZ", None, 25, 0)
    for sql in (list_sql, count_sql):
        assert f"({frag})" in sql
        assert "NOT coalesce(l.excluded_no_item, false)" in sql
        assert "l.state_code IS NOT NULL" in sql
        assert "FROM topic_meeting_lean l" in sql
    assert params == ["ZZ", 7, 25, 0]


def test_v1_data_centers_read_their_own_mart() -> None:
    list_sql, count_sql, params = trm.build_v1_sql(DATA_CENTERS_TOPIC_ID, "against", None, None, 10, 20)
    assert "FROM data_center_meeting_lean l" in count_sql
    assert "topic_id" not in count_sql
    assert params == [10, 20]
    assert "LIMIT $1 OFFSET $2" in list_sql


@pytest.mark.parametrize("side", list(TopicSide))
def test_v4_reading_filters_the_side_stance_column(side: TopicSide) -> None:
    v4_counts, _ = build_v4_lean_sql(7, "ZZ", None, side, "t.p1")
    col = readings.SIDE_STANCE_COLUMN[side]
    assert f"count(*) FILTER (WHERE {col} = 'for')::int AS public_for_meetings" in v4_counts
    list_sql, count_sql, params = trm.build_v4_sql(7, "for", side, "t.p1", "ZZ", None, 25, 0)
    assert f"{col} = $4" in count_sql and f"{col} = $4" in list_sql
    assert "s.state_code IS NOT NULL" in count_sql
    assert params == [7, "t.p1", "ZZ", "for", 25, 0]
    assert re.search(r"LIMIT \$5 OFFSET \$6", list_sql)


def test_lists_v1_meetings_with_total(monkeypatch) -> None:
    conn = _Conn(rows=[_row()], total=12)
    r = _get(monkeypatch, conn, {"reading": "against", "state": "zz", "limit": 1})
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 12
    assert body["reading_source"] == "v1" and body["proposition"] is None
    assert body["state_code"] == "ZZ"
    assert body["items"] == [
        {"video_id": "vid1", "title": "Regular meeting", "date": "2026-03-03", "jurisdiction_name": "Testville", "state_code": "ZZ"}
    ]
    count_call = next(c for c in conn.calls if c[0].startswith("SELECT count(*)"))
    assert count_call[1] == ("ZZ", 7)


def test_v4_topic_reads_the_resolved_proposition(monkeypatch) -> None:
    conn = _Conn(rows=[_row(title=None, meeting_date=None)], total=3)
    choice = PropositionChoice(slug="t.p2", propositions=(("t.p1", "One"), ("t.p2", "Two")))
    r = _get(monkeypatch, conn, {"reading": "split", "side": "council"}, choice=choice)
    body = r.json()
    assert body["reading_source"] == "v4" and body["proposition"] == "t.p2" and body["side"] == "council"
    assert body["total"] == 3
    assert body["items"][0]["title"] is None and body["items"][0]["date"] is None
    assert any(c[1][:2] == (7, "t.p2") and "s.cou = $3" in c[0] for c in conn.calls)


def test_city_needs_a_state(monkeypatch) -> None:
    conn = _Conn(total=0)
    body = _get(monkeypatch, conn, {"reading": "for", "city": "Testville"}).json()
    assert body["city"] is None
    assert all("Testville" not in str(c[1]) for c in conn.calls)


def test_unknown_topic_is_404(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(topic_id=None), {"reading": "for"}).status_code == 404


def test_bad_reading_is_422(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(), {"reading": "neutral"}).status_code == 422


def test_unpublished_mart_is_an_empty_list(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn(missing=True), {"reading": "for"}).json()
    assert body["total"] == 0 and body["items"] == [] and body["topic_id"] is None
