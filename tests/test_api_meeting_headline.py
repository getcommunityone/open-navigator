"""#1846: meeting cards carry the AI headline (public.meeting_headline) as nullable ``headline_*`` fields.

The DB layer is mocked: a fake pool records SQL and returns canned rows.
"""

from __future__ import annotations

import asyncio
import json
from datetime import date
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.headline import headline_fields
from api.routes import meeting_browse, topics

SURNAME = "Pemberton"
HOUSE = "4127"
PRIVATE = f"Johnathan {SURNAME} of {HOUSE} Elmwood Street asked for a variance."


class _Row(dict):
    """asyncpg.Record stand-in."""


class _Conn:
    def __init__(self, rows: list[dict[str, Any]], total: int = 0):
        self.rows = [_Row(r) for r in rows]
        self.total = total
        self.calls: list[str] = []

    async def fetchval(self, sql: str, *params: Any):
        self.calls.append(sql)
        return self.total

    async def fetch(self, sql: str, *params: Any):
        if sql == meeting_browse._LEAD_DECISION_SQL:
            return []  # the cards' extra query (#5340), tested in api/tests/test_meeting_lead_decision_5340.py
        if sql == meeting_browse._LINKED_PLACE_SQL:
            return []  # the place a meeting is linked to (#5566), tested in tests/test_api_home_decisions_5566.py
        if "SELECT DISTINCT proposition_slug" in sql:
            return []  # no v4 readings: the v1 path
        self.calls.append(sql)
        return self.rows


class _Pool:
    def __init__(self, conn: _Conn):
        self.conn = conn

    def acquire(self):
        conn = self.conn

        class _A:
            async def __aenter__(self):
                return conn

            async def __aexit__(self, *_):
                return None

        return _A()


def _get(monkeypatch, module, conn: _Conn, path: str, params: dict[str, Any] | None = None):
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(module, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(module.router, prefix="" if module is topics else "/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(path, params=params)

    return asyncio.run(go())


def _card_row(**kw) -> dict[str, Any]:
    base = dict(
        event_meeting_id=4021, meeting_title="City Council", jurisdiction_name="Tuscaloosa", city="Tuscaloosa",
        state_code="AL", state="Alabama", meeting_date=date(2026, 6, 2), decision_count=3, question_count=1,
        video_id="abc123", headline_title=None, headline_summary=None, headline_decisions=None,
    )
    base.update(kw)
    return base


def test_headline_fields_all_null_without_a_headline() -> None:
    assert headline_fields(_Row(headline_title=None, headline_summary=None, headline_decisions=None)) == {}
    assert headline_fields(_Row(video_id="x")) == {}  # a row selected without the join


def test_meeting_list_returns_headline(monkeypatch) -> None:
    decisions = [{"headline": "Approved the budget", "outcome": "approved"}]
    row = _card_row(
        headline_title="Council adopts budget", headline_summary="The council adopted the 2027 budget.",
        headline_decisions=json.dumps(decisions),  # jsonb arrives as text without a codec
    )
    conn = _Conn([row], total=1)
    r = _get(monkeypatch, meeting_browse, conn, "/api/meetings", {"sort": "decisions"})
    assert r.status_code == 200
    item = r.json()["items"][0]
    assert item["headline_title"] == "Council adopts budget"
    assert item["headline_summary"] == "The council adopted the 2027 budget."
    assert item["headline_decisions"] == decisions
    assert item["headline_source"] == "ai_headline"
    assert item["title"] == "City Council"  # existing fields are left as they were
    assert "LEFT JOIN meeting_headline" in conn.calls[-1]


def test_meeting_list_without_headline_is_null(monkeypatch) -> None:
    conn = _Conn([_card_row()], total=1)
    r = _get(monkeypatch, meeting_browse, conn, "/api/meetings", {"sort": "decisions"})
    item = r.json()["items"][0]
    for k in ("headline_title", "headline_summary", "headline_decisions", "headline_source"):
        assert item[k] is None


def test_meeting_list_redacts_headline_text(monkeypatch) -> None:
    row = _card_row(
        headline_title=PRIVATE, headline_summary=PRIVATE,
        headline_decisions=[{"headline": PRIVATE, "outcome": "discussed"}],
    )
    conn = _Conn([row], total=1)
    r = _get(monkeypatch, meeting_browse, conn, "/api/meetings", {"sort": "decisions"})
    body = json.dumps(r.json())
    assert SURNAME not in body
    assert HOUSE not in body
    assert r.json()["items"][0]["headline_decisions"][0]["outcome"] == "discussed"


def test_topic_meetings_carry_headline(monkeypatch) -> None:
    common = dict(
        state_code="AL", state="Alabama", city="Tuscaloosa", jurisdiction_name="Tuscaloosa", video_url=None,
        evidence_passage="<mark>fluoride</mark>",
    )
    rows = [
        dict(video_id="v1", event_title="Council", event_date=date(2026, 5, 1), n_keyword_hits=2, **common,
             headline_title="Fluoride vote", headline_summary="Council voted.",
             headline_decisions=[{"headline": "Kept fluoride", "outcome": "approved"}]),
        dict(video_id="v2", event_title="Board", event_date=date(2026, 5, 2), n_keyword_hits=1, **common,
             headline_title=None, headline_summary=None, headline_decisions=None),
    ]

    async def boom(*a, **k):
        raise asyncpg.exceptions.UndefinedTableError("said tables missing")

    # Force the plain-list path, which reads the headline in the same query.
    monkeypatch.setattr(topics, "fetchrow_tier_aware", boom)
    monkeypatch.setattr(topics, "fetch_tier_aware", boom)
    conn = _Conn(rows, total=2)
    r = _get(monkeypatch, topics, conn, "/api/topics/7/meetings")
    assert r.status_code == 200
    a, b = r.json()["items"]
    assert a["headline_title"] == "Fluoride vote" and a["headline_source"] == "ai_headline"
    assert a["headline_decisions"] == [{"headline": "Kept fluoride", "outcome": "approved"}]
    assert b["headline_title"] is None and b["headline_source"] is None and b["headline_decisions"] is None


def test_meeting_list_is_served_when_the_lead_decision_query_fails(monkeypatch) -> None:
    class _NoLead(_Conn):
        async def fetch(self, sql: str, *params: Any):
            if sql == meeting_browse._LEAD_DECISION_SQL:
                raise KeyError("meeting_summary")
            return await super().fetch(sql, *params)

    r = _get(monkeypatch, meeting_browse, _NoLead([_card_row()], total=1), "/api/meetings", {"sort": "interesting"})
    assert r.status_code == 200
    card = r.json()["items"][0]
    assert card["meeting_id"] == 4021 and card["lead_decision"] is None
