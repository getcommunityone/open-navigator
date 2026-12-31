"""A place's own meeting list (#4605): transcribed meetings from 2025 on and meetings read from meeting platforms.

GET /api/meetings?jurisdiction_id=…&sort=recent adds two legs: public.place_transcribed_meeting and
public.place_platform_meeting. The DB layer is mocked: ``get_db_pool`` returns a fake pool that records SQL and params
and returns canned rows. The dbt side (date cut at build, dedupe, labels) is checked by the models' schema tests and
the singular tests ``assert_place_platform_meeting_*``; this file checks the API's share.
"""

from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.content_safety import safe_sql
from api.routes import meeting_browse

PATH = "/api/meetings"
ROOT = Path(__file__).resolve().parents[1]
PLACE = "philadelphia_4260000"


class _Row(dict):
    """asyncpg.Record stand-in: mapping access plus keys()."""


class _Conn:
    def __init__(self, rows=None, total=0, missing: str | None = None):
        self.rows = [_Row(r) for r in (rows or [])]
        self.total = total
        self.missing = missing
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    def _maybe_fail(self, sql: str) -> None:
        if self.missing and self.missing in sql:
            raise asyncpg.exceptions.UndefinedTableError(f'relation "{self.missing}" does not exist')

    async def fetchval(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        self._maybe_fail(sql)
        return self.total

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        self._maybe_fail(sql)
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
    def _get(conn: _Conn, params: dict[str, Any]) -> httpx.Response:
        async def pool():
            return _Pool(conn)

        monkeypatch.setattr(meeting_browse, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(meeting_browse.router, prefix="/api")

        async def go():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.get(PATH, params=params)

        return asyncio.run(go())

    return _get


PF_NULL = {c: None for c in meeting_browse._PF_COLS}


def _held(**kw) -> dict[str, Any]:
    base = dict(
        analyzed=False, event_meeting_id=None, meeting_title="City Council Stated Meeting",
        jurisdiction_name="Philadelphia", city="Philadelphia", state_code="PA", state="Pennsylvania",
        meeting_date=date(2025, 3, 6), decision_count=0, question_count=0, video_id="phl2025a",
        video_url="https://www.youtube.com/watch?v=phl2025a", evidence=None, evidence_label=None,
        evidence_start_seconds=None, op_meeting_id=None, op_url=None, **PF_NULL,
    )
    base.update(kw)
    return base


def _platform(**kw) -> dict[str, Any]:
    base = {
        "analyzed": False, "event_meeting_id": None, "meeting_title": "Committee on Finance",
        "jurisdiction_name": "Philadelphia", "city": None, "state_code": "PA", "state": "Pennsylvania",
        "meeting_date": date(2025, 9, 17), "decision_count": 0, "question_count": 0, "video_id": None,
        "video_url": "https://phila.granicus.com/player/clip/9001", "evidence": None, "evidence_label": None,
        "evidence_start_seconds": None, "op_meeting_id": None, "op_url": None,
        "pf_id": "5f1c0d", "pf_platform": "legistar", "pf_platform_label": "Legistar",
        "pf_record_label": "Agenda, minutes and video",
        "pf_source_url": "https://phila.legistar.com/MeetingDetail.aspx?ID=9001",
        "pf_agenda_url": "https://phila.legistar.com/View.ashx?M=A&ID=9001",
        "pf_minutes_url": "https://phila.legistar.com/View.ashx?M=M&ID=9001",
        "pf_body_type": "committee", "pf_body_type_label": "Committee", "pf_agenda_items": None,
    }
    base.update(kw)
    return base


def _sqls(conn: _Conn) -> tuple[str, str]:
    return conn.calls[0][0], conn.calls[1][0]


def test_a_record_titled_only_agenda_takes_its_boards_name(get) -> None:
    """#5777: "Agenda" names a file, not a meeting; the board's name on record is used when there is one."""
    conn = _Conn(rows=[], total=0)
    get(conn, {"jurisdiction_id": PLACE, "sort": "recent"})
    list_sql = _sqls(conn)[1]
    assert "IN ('agenda', 'minutes', 'agenda and minutes')" in list_sql
    assert "COALESCE(p.body_name, p.meeting_title)" in list_sql


def test_a_place_list_reads_both_new_legs_with_the_place_and_the_date_cut(get) -> None:
    conn = _Conn(rows=[], total=0)
    r = get(conn, {"jurisdiction_id": PLACE, "sort": "recent"})
    assert r.status_code == 200
    for sql in _sqls(conn):
        assert "FROM place_transcribed_meeting h" in sql
        assert "FROM place_platform_meeting p" in sql
        assert "h.jurisdiction_id = $1" in sql and "p.jurisdiction_id = $1" in sql
        # date cut: never later than today at request time (2025-01-01 lower bound is the dbt build's)
        assert "h.meeting_date <= current_date" in sql and "p.meeting_date <= current_date" in sql
        # never transcript text at request time (#496), and no trend table
        assert "event_documents" not in sql and "recorded_meeting_year" not in sql
    assert conn.calls[0][1] == (PLACE,)
    assert conn.calls[1][1] == (PLACE, 24, 0)


def test_an_unsafe_platform_title_is_neither_listed_nor_counted(get) -> None:
    conn = _Conn(rows=[], total=0)
    get(conn, {"jurisdiction_id": PLACE, "sort": "recent"})
    safe = safe_sql("p.meeting_title", "p.body_name")  # what it matches: tests/db/test_platform_meeting_key_5716.py
    assert all(safe in sql for sql in _sqls(conn))


def test_transcribed_leg_never_repeats_a_video_another_leg_lists(get) -> None:
    conn = _Conn(rows=[], total=0)
    get(conn, {"jurisdiction_id": PLACE, "sort": "recent"})
    count_sql, _ = _sqls(conn)
    assert "NOT EXISTS (SELECT 1 FROM recent_transcribed_meeting r3 WHERE r3.video_id = h.video_id)" in count_sql
    assert "NOT EXISTS (SELECT 1 FROM meeting_browse mb3 WHERE mb3.video_id = h.video_id)" in count_sql


def test_open_publica_dedupe_runs_only_when_that_leg_is_on(get) -> None:
    conn = _Conn(rows=[], total=0)
    get(conn, {"jurisdiction_id": PLACE, "sort": "recent"})
    assert "p.openpublica_meeting_id IS NULL" not in conn.calls[0][0]

    conn = _Conn(rows=[], total=0)
    get(conn, {"jurisdiction_id": PLACE, "sort": "recent", "include_openpublica": "true"})
    sql = conn.calls[0][0]
    assert "p.openpublica_meeting_id IS NULL" in sql
    assert "FROM place_transcribed_meeting h2 WHERE h2.video_id = o.video_id" in sql


@pytest.mark.parametrize(
    "params",
    [
        {"state": "PA", "sort": "recent"},
        {"city": "Philadelphia", "state": "PA", "sort": "recent"},
        {"sort": "recent"},
        {"jurisdiction_id": PLACE, "sort": "interesting"},
        {"jurisdiction_id": PLACE, "sort": "recent", "topic_id": 51},
    ],
)
def test_only_a_place_list_gets_the_new_legs(get, params) -> None:
    conn = _Conn(rows=[], total=0)
    assert get(conn, params).status_code == 200
    assert all("place_transcribed_meeting" not in sql and "place_platform_meeting" not in sql for sql, _ in conn.calls)


def test_held_transcribed_card_shows_its_date_and_recording(get) -> None:
    conn = _Conn(rows=[_held()], total=1)
    (item,) = get(conn, {"jurisdiction_id": PLACE, "sort": "recent"}).json()["items"]
    assert item["date"] == "2025-03-06"
    assert item["analyzed"] is False and item["meeting_id"] is None
    assert item["video_url"] == "https://www.youtube.com/watch?v=phl2025a"
    assert item["source"] is None and item["record_label"] is None and item["source_url"] is None
    assert item["decision_count"] == 0 and item["evidence"] is None


def test_platform_card_is_labelled_by_its_records_and_links_its_source(get) -> None:
    conn = _Conn(rows=[_platform()], total=1)
    (item,) = get(conn, {"jurisdiction_id": PLACE, "sort": "recent"}).json()["items"]
    assert item["source"] == "platform"
    assert item["record_label"] == "Agenda, minutes and video"
    assert item["platform"] == "legistar" and item["platform_label"] == "Legistar"
    assert item["source_url"] == "https://phila.legistar.com/MeetingDetail.aspx?ID=9001"
    assert item["agenda_url"].endswith("M=A&ID=9001") and item["minutes_url"].endswith("M=M&ID=9001")
    assert item["video_url"] == "https://phila.granicus.com/player/clip/9001"
    assert item["platform_meeting_id"] == "5f1c0d"
    assert item["date"] == "2025-09-17"
    # never transcribed or analyzed
    assert item["analyzed"] is False and item["meeting_id"] is None and item["video_id"] is None
    assert item["decision_count"] == 0 and item["question_count"] == 0 and item["has_decisions"] is False
    assert item["evidence"] is None and item["jump_url"] is None
    assert item["body_type"] == "committee" and item["body_type_label"] == "Committee"


def test_one_platform_meeting_by_its_id(monkeypatch) -> None:
    """GET /api/meetings/platform/{id} (#5915): the list's own card, or 404."""
    class _One(_Conn):
        async def fetch(self, sql: str, *params: Any):
            if sql == meeting_browse._PLACE_SQL:
                return []
            self.calls.append((sql, params))
            return self.rows

    def call(conn: _Conn) -> httpx.Response:
        async def pool():
            return _Pool(conn)

        monkeypatch.setattr(meeting_browse, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(meeting_browse.router, prefix="/api")

        async def go():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.get(f"{PATH}/platform/5f1c0d")

        return asyncio.run(go())

    conn = _One(rows=[_platform()])
    body = call(conn).json()
    assert body["platform_meeting_id"] == "5f1c0d" and body["source"] == "platform"
    assert body["video_url"] == "https://phila.granicus.com/player/clip/9001"
    assert body["analyzed"] is False and body["video_id"] is None
    sql, params = conn.calls[0]
    assert params == ("5f1c0d",)
    assert "meeting_date <= current_date" in sql and safe_sql("p.meeting_title", "p.body_name") in sql
    # A file's name is replaced by the board's, by the same rule as the list.
    assert meeting_browse._PF_TITLE in sql
    assert call(_One(rows=[])).status_code == 404

    class _NoPlaces(_One):
        async def fetch(self, sql: str, *params: Any):
            if sql == meeting_browse._PLACE_SQL:
                raise RuntimeError("places are down")
            return await super().fetch(sql, *params)

    res = call(_NoPlaces(rows=[_platform(jurisdiction_id=PLACE)]))
    assert res.status_code == 200 and res.json()["jurisdiction_id"] is None


def test_agenda_only_platform_card_has_no_video(get) -> None:
    row = _platform(pf_record_label="Agenda", video_url=None, pf_minutes_url=None,
                    pf_source_url="https://www.mccall.id.us/AgendaCenter/ViewFile/Agenda/_11302026-481",
                    meeting_title=None, pf_platform="civicplus_agenda_center",
                    pf_platform_label="CivicPlus Agenda Center", pf_body_type=None, pf_body_type_label=None)
    (item,) = get(_Conn(rows=[row], total=1), {"jurisdiction_id": PLACE, "sort": "recent"}).json()["items"]
    assert item["record_label"] == "Agenda" and item["video_url"] is None and item["minutes_url"] is None
    assert item["title"] is None and item["body_type"] is None
    assert item["source_url"].startswith("https://www.mccall.id.us/AgendaCenter/")


def test_a_platform_card_carries_what_is_on_its_agenda(get) -> None:
    """#5814: "Agenda" alone says nothing; the card names up to three items, and never an unsafe one."""
    raw = '["Rezoning of the old mill on River Street", "Award of the 2027 paving contract", "Free porn videos"]'
    rows = [_platform(pf_agenda_items=raw), _platform(pf_id="5f1c0e")]
    conn = _Conn(rows=rows, total=2)
    read, unread = get(conn, {"jurisdiction_id": PLACE, "sort": "recent"}).json()["items"]
    assert read["agenda_items"] == ["Rezoning of the old mill on River Street", "Award of the 2027 paving contract"]
    assert unread["agenda_items"] == []
    # from the whole row, so a database published before the column still answers
    assert "to_jsonb(p) ->> 'agenda_items' AS pf_agenda_items" in _sqls(conn)[1]


def test_body_filter_reads_the_platform_meetings_own_body(get) -> None:
    conn = _Conn(rows=[], total=0)
    get(conn, {"jurisdiction_id": PLACE, "sort": "recent", "body_type": "council"})
    sql, params = conn.calls[0]
    assert "p.body_type = $2" in sql
    assert "JOIN meeting_body_type bt ON bt.video_id = h.video_id" in sql
    assert params == (PLACE, "council")


def test_q_filters_the_new_legs_like_the_others(get) -> None:
    conn = _Conn(rows=[], total=0)
    get(conn, {"jurisdiction_id": PLACE, "sort": "recent", "q": "finance"})
    sql = conn.calls[0][0]
    assert "(h.meeting_title ILIKE $2 OR h.jurisdiction_name ILIKE $2)" in sql
    assert "(p.meeting_title ILIKE $2 OR p.jurisdiction_name ILIKE $2)" in sql


@pytest.mark.parametrize("table", ["place_transcribed_meeting", "place_platform_meeting"])
def test_a_missing_place_table_serves_the_list_without_both(get, table) -> None:
    conn = _Conn(rows=[_held(video_id="recent1")], total=1, missing=table)
    r = get(conn, {"jurisdiction_id": PLACE, "sort": "recent"})
    assert r.status_code == 200 and r.json()["pagination"]["total"] == 1
    last = conn.calls[-1][0]
    assert "recent_transcribed_meeting" in last
    assert "place_transcribed_meeting" not in last and "place_platform_meeting" not in last


def test_union_columns_line_up_on_every_leg() -> None:
    """Every leg selects the same number of columns (a UNION ALL would fail in Postgres otherwise)."""
    _, list_sql, _ = meeting_browse._recent_union_sql(
        None, None, None, include_openpublica=True, body_type=None, jurisdiction_id=PLACE
    )
    legs = list_sql.split("SELECT * FROM (", 1)[1].split(") cards", 1)[0].split("UNION ALL")
    assert len(legs) == 5
    for leg in legs:
        for c in meeting_browse._PF_COLS:
            assert f"AS {c}" in leg, (c, leg[:120])


def test_new_models_feed_no_trend() -> None:
    """recorded_meeting_year and its catalog never read the place-list models (#2559)."""
    marts = ROOT / "dbt_project" / "models"
    for name in ("recorded_meeting_year.sql", "recorded_meeting_quarter.sql", "int_recorded_meeting.sql"):
        for path in marts.rglob(name):
            text = path.read_text()
            assert "place_transcribed_meeting" not in text and "place_platform_meeting" not in text, path


def test_new_models_are_served_from_public() -> None:
    macro = (ROOT / "dbt_project" / "macros" / "publish_public_serving.sql").read_text()
    for name in ("place_transcribed_meeting", "place_platform_meeting"):
        assert f"'{name}'" in macro
