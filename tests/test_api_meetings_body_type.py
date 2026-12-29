"""GET /api/meetings?body_type= and GET /api/meetings/bodies (#2822).

The DB layer is mocked: rows are test stand-ins shaped like public.meeting_body_type,
not warehouse figures.
"""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api.routes import meeting_browse

BODY_TYPES = [
    "council", "county_commission", "school_board", "planning_zoning", "committee",
    "board_of_health", "parks_recreation", "housing_authority", "other_board",
]


class _Row(dict):
    """asyncpg.Record stand-in."""


class _Conn:
    def __init__(self, rows=None, total=0):
        self.rows = [_Row(r) for r in (rows or [])]
        self.total = total
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetchval(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return self.total

    async def fetch(self, sql: str, *params: Any):
        if sql == meeting_browse._LEAD_DECISION_SQL:
            return []  # the cards' extra query (#5340), tested in api/tests/test_meeting_lead_decision_5340.py
        if sql == meeting_browse._LINKED_PLACE_SQL:
            return []  # the place a meeting is linked to (#5566), tested in tests/test_api_home_decisions_5566.py
        self.calls.append((sql, params))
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
    def _get(conn: _Conn, path: str, params: dict[str, Any] | None = None) -> httpx.Response:
        async def pool():
            return _Pool(conn)

        monkeypatch.setattr(meeting_browse, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(meeting_browse.router, prefix="/api")

        async def go():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.get(path, params=params)

        return asyncio.run(go())

    return _get


def _analyzed(**kw) -> dict[str, Any]:
    base = dict(
        analyzed=True, event_meeting_id=4021, meeting_title="Planning Commission",
        jurisdiction_name="Tuscaloosa", city="Tuscaloosa", state_code="AL", state="Alabama",
        meeting_date=date(2026, 6, 2), decision_count=3, question_count=1, video_id="abc123",
        video_url=None, evidence=None, evidence_label=None, evidence_start_seconds=None,
        body_type="planning_zoning", body_type_label="Planning and zoning",
    )
    base.update(kw)
    return base


def test_body_type_filters_plain_path_and_count(get) -> None:
    conn = _Conn(rows=[_analyzed()], total=1)
    r = get(conn, "/api/meetings", {"body_type": "planning_zoning", "sort": "interesting"})
    assert r.status_code == 200
    body = r.json()
    assert body["pagination"]["total"] == 1
    assert body["items"][0]["body_type"] == "planning_zoning"
    assert body["items"][0]["body_type_label"] == "Planning and zoning"
    for sql, params in conn.calls:  # count and list use the same filter
        assert "meeting_body_type" in sql
        assert "planning_zoning" in params


def test_body_type_filters_every_recent_union_leg(get) -> None:
    conn = _Conn(rows=[_analyzed()], total=1)
    r = get(conn, "/api/meetings", {"body_type": "school_board", "include_openpublica": "true"})
    assert r.status_code == 200
    for sql, params in conn.calls:
        assert sql.count("meeting_body_type") >= 3  # meeting_browse, recent, openpublica
        assert "'openpublica:' || o.meeting_id" in sql
        assert "school_board" in params


def test_card_without_body_row_has_null_body(get) -> None:
    row = _analyzed(body_type=None, body_type_label=None)
    r = get(_Conn(rows=[row], total=1), "/api/meetings")
    item = r.json()["items"][0]
    assert item["body_type"] is None and item["body_type_label"] is None


def test_unknown_body_type_is_422(get) -> None:
    assert get(_Conn(), "/api/meetings", {"body_type": "wizard_council"}).status_code == 422


@pytest.mark.parametrize("body_type", BODY_TYPES)
def test_all_nine_body_types_accepted(get, body_type) -> None:
    assert get(_Conn(), "/api/meetings", {"body_type": body_type}).status_code == 200


def test_bodies_lists_most_first_with_totals(get) -> None:
    rows = [
        {"body_type": "council", "body_type_label": "City or town council", "meetings": 40},
        {"body_type": "planning_zoning", "body_type_label": "Planning and zoning", "meetings": 12},
        {"body_type": None, "body_type_label": None, "meetings": 8},
    ]
    conn = _Conn(rows=rows)
    r = get(conn, "/api/meetings/bodies", {"state": "Alabama", "city": "Tuscaloosa"})
    assert r.status_code == 200
    body = r.json()
    assert [b["body_type"] for b in body["bodies"]] == ["council", "planning_zoning"]
    assert body["bodies"][0] == {
        "body_type": "council", "body_type_label": "City or town council", "meetings": 40,
    }
    assert body["meetings_with_body"] == 52
    assert body["meetings_total"] == 60
    sql, params = conn.calls[0]
    # #2866: the meetings search lists (both legs, the same exact place match as count_events), not a
    # substring match over the whole body catalog.
    assert "meeting_body_type" in sql and "event_meeting em" in sql and "event_documents ed" in sql
    assert "ILIKE" not in sql and "lower(em.jurisdiction_name) = lower($2)" in sql
    assert list(params) == ["AL", "Tuscaloosa"]


def test_bodies_jurisdiction_filter_and_empty(get) -> None:
    conn = _Conn(rows=[])
    r = get(conn, "/api/meetings/bodies", {"state": "AL", "jurisdiction_id": "0177256"})
    assert r.json() == {"bodies": [], "meetings_with_body": 0, "meetings_total": 0}
    assert "0177256" in conn.calls[0][1]


def test_bodies_requires_state(get) -> None:
    assert get(_Conn(), "/api/meetings/bodies").status_code == 422


def test_bodies_route_is_registered_in_the_real_app() -> None:
    """No /meetings/{id} catch-all shadows it (the detail router is /meeting, singular)."""
    from api.main import app

    paths = [getattr(r, "path", "") for r in app.routes]
    assert "/api/meetings/bodies" in paths
    assert not any(p.startswith("/api/meetings/{") and p.count("/") == 3 and "bills" not in p for p in paths)


def test_recent_union_defers_body_type_join_when_unfiltered() -> None:
    """#3637: when body_type is unset, count_sql skips meeting_body_type and list_sql joins it after LIMIT."""
    count_sql, list_sql, params = meeting_browse._recent_union_sql(None, None, None, include_openpublica=False, body_type=None)
    assert params == []
    assert "meeting_body_type" not in count_sql
    assert list_sql.count("meeting_body_type") == 1
    assert list_sql.index("LIMIT") < list_sql.index("meeting_body_type")

    count_op, list_op, _ = meeting_browse._recent_union_sql(None, None, None, include_openpublica=True, body_type=None)
    assert "meeting_body_type" not in count_op
    assert list_op.count("meeting_body_type") == 1
    assert list_op.index("LIMIT") < list_op.index("meeting_body_type")

    count_f, list_f, params_f = meeting_browse._recent_union_sql(None, None, None, include_openpublica=True, body_type="council")
    assert params_f == ["council"]
    assert count_f.count("meeting_body_type") == 3
    assert list_f.count("meeting_body_type") == 3
