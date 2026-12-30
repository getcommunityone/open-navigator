"""GET /api/topics/{topic}/counted-meetings (#1292): the meetings behind the Overview's meetings count.

No warehouse: a fake pool. Rows are test-only stand-ins.
"""

from __future__ import annotations

import asyncio
import datetime as dt
from decimal import Decimal
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import topic_counted_meetings as tcm
from api.routes import topics


class _Conn:
    def __init__(self, topic_id=7, rows=None, total=0, missing=None, names=None):
        self.topic_id = topic_id
        self.names = names or []  # the names topic_meeting files the asked governments under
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
        if "FROM matched g" in sql:
            return [{"jurisdiction_name": n} for n in self.names]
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
    "excerpt": None,
    "start_seconds": None,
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
        "excerpt": None,
        "start_seconds": None,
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


def test_an_unsafe_or_student_title_is_left_out_and_the_meeting_still_counts(monkeypatch):
    rows = [{**ROW, "title": "Free porn videos"}, {**ROW, "video_id": "vid-2", "title": "Honors Night 2026"}]
    d = _get(monkeypatch, _Conn(rows=rows, total=2)).json()
    assert [i["title"] for i in d["items"]] == [None, None]
    assert d["total"] == 2


def test_each_meeting_brings_the_words_that_matched(monkeypatch):
    # #5597: a list under a topic shows why each meeting is in it, for the nation too.
    said = "rules for a <mark>data center</mark> on the north side"
    items = _get(monkeypatch, _Conn(rows=[{**ROW, "excerpt": said, "start_seconds": Decimal("125.4")}], total=1)).json()["items"]
    assert items[0]["excerpt"] == said and items[0]["start_seconds"] == 125.4
    assert "event_title" not in items[0]


@pytest.mark.parametrize(
    "row",
    [
        {"title": "Honors Night 2026", "excerpt": "about the <mark>shelter</mark>"},
        {"title": "Test council meeting", "excerpt": "that <mark>shelter</mark> is bullshit"},
    ],
)
def test_the_words_of_a_student_event_or_unsafe_words_are_never_quoted(monkeypatch, row):
    d = _get(monkeypatch, _Conn(rows=[{**ROW, **row, "start_seconds": Decimal(9)}], total=1)).json()
    assert d["total"] == 1
    assert d["items"][0]["excerpt"] is None and d["items"][0]["start_seconds"] is None


def test_the_words_are_served_through_the_privacy_filter(monkeypatch):
    said = "Next is Johnathan Pemberton of 4127 Elmwood Street about the <mark>shelter</mark>."
    text = _get(monkeypatch, _Conn(rows=[{**ROW, "excerpt": said}], total=1)).json()["items"][0]["excerpt"]
    assert "Pemberton" not in text and "4127" not in text and "<mark>shelter</mark>" in text
    # A school board is known by its title as well as by its place, so a student's first name goes.
    school = {**ROW, "title": "Board of Education Meeting", "excerpt": "Thank you to Ethan for his talk on the <mark>shelter</mark>."}
    assert "Ethan" not in _get(monkeypatch, _Conn(rows=[school], total=1)).json()["items"][0]["excerpt"]


@pytest.mark.parametrize(
    ("video_id", "title", "stored", "served"),
    [
        # A government posts an old recording today: the title says when the meeting was.
        ("abcdefghijk", "December 3rd, 2024   City Council Meeting", dt.date(2026, 12, 29), "2024-12-03"),
        ("abcdefghijk", "Board of Education Meeting 3/21/24", dt.date(2026, 12, 26), "2024-03-21"),
        ("abcdefghijk", "2025-10-09 Council", dt.date(2026, 12, 26), "2025-10-09"),
        # The usual day or two between a meeting and its posting is the warehouse's to settle.
        ("abcdefghijk", "City Council December 1, 2026", dt.date(2026, 12, 3), "2026-12-03"),
        # January, and last year's number still in the clerk's fingers.
        ("abcdefghijk", "City Council January 6, 2025", dt.date(2026, 1, 7), "2026-01-07"),
        # A later day, a day that isn't one, and no day.
        ("abcdefghijk", "Prevention Council Dec. 17, 2027", dt.date(2026, 12, 18), "2026-12-18"),
        ("abcdefghijk", "City Council February 30, 2024", dt.date(2026, 12, 18), "2026-12-18"),
        ("abcdefghijk", "City Council", dt.date(2026, 12, 18), "2026-12-18"),
        # Open Publica's titles are written by a model.
        ("openpublica:abc", "Plan Commission: Meeting of January 12, 2024", dt.date(2026, 6, 13), "2026-06-13"),
    ],
)
def test_an_old_meeting_posted_today_keeps_its_own_day(monkeypatch, video_id, title, stored, served):
    row = {**ROW, "video_id": video_id, "title": title, "meeting_date": stored}
    assert _get(monkeypatch, _Conn(rows=[row], total=1)).json()["items"][0]["date"] == served


def test_named_governments_narrow_the_count_and_the_list_alike(monkeypatch):
    # #5597: the county open on the explorer's map.
    conn = _Conn(rows=[ROW], total=1, names=["Testville", "Test County"])
    r = _get(monkeypatch, conn, params={"state": "zz", "limit": 10, "jurisdiction_ids": "testville_1, test_2,testville_1"})
    assert r.status_code == 200
    assert r.json()["total"] == 1 and r.json()["state_code"] == "ZZ"
    match = next(c for c in conn.calls if "FROM matched g" in c[0])
    assert match[1] == (7, "ZZ", ["testville_1", "test_2"])
    names = ["Testville", "Test County"]
    assert next(c for c in conn.calls if c[0] == tcm.PLACES_COUNT_SQL)[1] == (7, "ZZ", names)
    assert next(c for c in conn.calls if c[0] == tcm.PLACES_LIST_SQL)[1] == (7, "ZZ", 10, 0, names)
    assert not any(c[0] in (tcm.COUNT_SQL, tcm.LIST_SQL) for c in conn.calls)


def test_governments_with_no_meeting_on_the_topic_list_nothing(monkeypatch):
    conn = _Conn(total=0)
    d = _get(monkeypatch, conn, params={"state": "ZZ", "jurisdiction_ids": "testville_1"}).json()
    assert d["available"] is True and d["total"] == 0 and d["items"] == []
    # No name matched, so none is asked for: never the whole state.
    assert next(c for c in conn.calls if c[0] == tcm.PLACES_COUNT_SQL)[1] == (7, "ZZ", [])


def test_the_named_governments_are_matched_as_the_map_matches_them():
    # /places' recorded_places and this list must agree on which government a name is, or the two numbers part.
    from api.routes.jurisdiction_match import jurisdiction_match_ctes

    match = jurisdiction_match_ctes(state_sql="$2", topic_sql="$1")
    assert match in topics._places_grouped_sql(True, prefer_topic=True)
    assert match in tcm._place_names_sql(True)
    for sql, n in ((tcm.PLACES_COUNT_SQL, 3), (tcm.PLACES_LIST_SQL, 5), (tcm.PLACES_LIST_NO_TITLE_SQL, 5)):
        assert "m.state_code IS NOT NULL" in sql and f"AND m.jurisdiction_name = ANY(${n}::text[])" in sql


def test_named_governments_need_a_state_and_are_never_cut_short(monkeypatch):
    assert _get(monkeypatch, _Conn(), params={"jurisdiction_ids": "testville_1"}).status_code == 422
    many = ",".join(f"t_{i}" for i in range(tcm.MAX_PLACE_IDS + 1))
    assert _get(monkeypatch, _Conn(), params={"state": "ZZ", "jurisdiction_ids": many}).status_code == 422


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
