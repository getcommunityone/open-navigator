"""Speaker names on story-map quotes from self-introductions (#1231).

GET /api/topics/{id}/states `newest[]` and the data-center mention cards carry speaker_display_name / speaker_role
from meeting_passage_speaker. The DB layer is mocked; the rows are test stand-ins, not warehouse figures.
"""

from __future__ import annotations

import asyncio
import datetime as dt
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import data_centers, topics
from api.speaker_hide import HIDDEN_PASSAGE_SQL

NEWEST = [
    {"topic_transcript_link_id": "t1", "video_id": "v1", "event_title": "Council", "event_date": dt.date(2026, 3, 1),
     "state_code": "TX", "state": "Texas", "city": "Austin", "jurisdiction_name": "Austin", "video_url": "u",
     "evidence_passage": "the <mark>pickleball</mark> courts", "n_keyword_hits": 1, "public_stance": None},
    {"topic_transcript_link_id": "t2", "video_id": "v2", "event_title": "Council", "event_date": None,
     "state_code": "WI", "state": "Wisconsin", "city": None, "jurisdiction_name": "Madison", "video_url": "u",
     "evidence_passage": "more <mark>pickleball</mark>", "n_keyword_hits": 1, "public_stance": "against"},
]


class _Conn:
    def __init__(self, speakers: list[dict[str, Any]] | None, error: bool = False, hidden: list[str] | None = None):
        self.speakers = speakers
        self.error = error
        self.hidden = set(hidden or [])
        self.calls: list[str] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append(sql)
        if "speaker_claim" in sql:
            asked = set(params[0] or [])
            return [{"public_comment_id": i} for i in self.hidden if i in asked]
        if "meeting_passage_speaker" in sql:
            if self.error:
                raise asyncpg.exceptions.UndefinedTableError('relation "meeting_passage_speaker" does not exist')
            return [s for s in (self.speakers or []) if s["topic_transcript_link_id"] in params[0]]
        if "DISTINCT ON" in sql:
            return NEWEST
        if "topic_transcript_link" in sql:
            return [{"state_code": "TX", "state": "Texas", "meetings": 3}, {"state_code": "WI", "state": "Wisconsin", "meetings": 1}]
        return []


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
    def _get(conn: _Conn) -> httpx.Response:
        async def pool():
            return _Pool(conn)

        monkeypatch.setattr(topics, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(topics.router)

        async def go():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.get("/api/topics/100001/states")

        return asyncio.run(go())

    return _get


def test_newest_carries_the_speaker_when_the_recording_names_them(get):
    r = get(_Conn([{"topic_transcript_link_id": "t1", "speaker_kind": "resident",
                    "speaker_display_name": "Jane D.", "speaker_role": "Resident"}]))
    assert r.status_code == 200
    by = {n["video_id"]: n for n in r.json()["newest"]}
    assert by["v1"]["speaker_display_name"] == "Jane D." and by["v1"]["speaker_role"] == "Resident"
    assert by["v2"]["speaker_display_name"] is None and by["v2"]["speaker_role"] is None


def test_a_hide_or_remove_clears_the_name_on_topic_states(get):
    speaker = {"topic_transcript_link_id": "t1", "speaker_kind": "resident",
               "speaker_display_name": "Jane D.", "speaker_role": "Resident",
               "meeting_passage_speaker_id": "ps-1", "meeting_speaker_intro_id": "intro-1"}
    hidden = get(_Conn([speaker], hidden=["ps-1"]))
    by = {n["video_id"]: n for n in hidden.json()["newest"]}
    assert by["v1"]["speaker_display_name"] is None and by["v1"]["speaker_role"] is None
    by_intro = {n["video_id"]: n for n in get(_Conn([speaker], hidden=["intro-1"])).json()["newest"]}
    assert by_intro["v1"]["speaker_display_name"] is None and by_intro["v1"]["speaker_role"] is None
    kept = {n["video_id"]: n for n in get(_Conn([speaker], hidden=["someone-else"])).json()["newest"]}
    assert kept["v1"]["speaker_display_name"] == "Jane D." and kept["v1"]["speaker_role"] == "Resident"


def test_missing_speaker_table_leaves_speakers_null(get):
    r = get(_Conn(None, error=True))
    assert r.status_code == 200
    assert all(n["speaker_display_name"] is None for n in r.json()["newest"])


def test_said_cte_filters_suppressed_speakers_defense_in_depth():
    items_sql, counts_sql = topics.said_sql(None)
    assert "s.speaker_kind IS DISTINCT FROM 'suppressed'" in items_sql
    assert "s.speaker_kind IS DISTINCT FROM 'suppressed'" in counts_sql


def test_topic_states_carries_archive_audio_url_only_when_https_archive(monkeypatch):
    class _MediaConn(_Conn):
        async def fetch(self, sql: str, *params: Any):
            if "FROM meeting_openpublica o" in sql and "ILIKE 'https://archive.org/%'" in sql:
                return [
                    {"video_id": "openpublica:m1", "video_url": "https://archive.org/download/op-m1/m1.mp4"},
                    {"video_id": "openpublica:m2", "video_url": "http://archive.org/download/insecure/m2.mp4"},
                    {"video_id": "openpublica:m3", "video_url": "https://other.example/m3.mp4"},
                ]
            if "DISTINCT ON" in sql:
                return [
                    {**NEWEST[0], "topic_transcript_link_id": "t1", "video_id": "openpublica:m1", "video_url": "https://www.openpublica.com/meetings/m1"},
                    {**NEWEST[1], "topic_transcript_link_id": "t2", "video_id": "openpublica:m2", "video_url": "https://www.openpublica.com/meetings/m2"},
                    {**NEWEST[1], "topic_transcript_link_id": "t3", "video_id": "openpublica:m3", "video_url": "https://www.openpublica.com/meetings/m3"},
                ]
            return await super().fetch(sql, *params)

    async def pool():
        return _Pool(_MediaConn([]))

    monkeypatch.setattr(topics, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(topics.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/topics/100001/states")

    r = asyncio.run(go())
    assert r.status_code == 200
    by = {n["video_id"]: n for n in r.json()["newest"]}
    assert by["openpublica:m1"]["audio_url"] == "https://archive.org/download/op-m1/m1.mp4"
    assert by["openpublica:m1"]["video_url"] == "https://www.openpublica.com/meetings/m1"
    assert by["openpublica:m2"]["audio_url"] is None
    assert by["openpublica:m3"]["audio_url"] is None


def test_a_resident_full_name_is_cut_to_first_l_again():
    assert topics.speaker_fields({"speaker_kind": "resident", "speaker_display_name": "Jane Doe",
                                  "speaker_role": None}) == ("Jane D.", None)
    assert topics.speaker_fields({"speaker_kind": "resident", "speaker_display_name": "Jane D."})[0] == "Jane D."
    assert topics.speaker_fields({"speaker_kind": "resident", "speaker_display_name": "Jane"})[0] == "Jane"


def test_an_official_keeps_name_and_title():
    assert topics.speaker_fields({"speaker_kind": "official", "speaker_display_name": "Walt Maddox",
                                  "speaker_role": "Mayor"}) == ("Walt Maddox", "Mayor")


def test_no_name_means_no_role():
    assert topics.speaker_fields({"speaker_kind": "suppressed", "speaker_display_name": None,
                                  "speaker_role": "Resident"}) == (None, None)
    assert topics.speaker_fields({"speaker_kind": "suppressed", "speaker_display_name": "Jane D.",
                                  "speaker_role": "Student"}) == (None, None)
    # #3064: non-suppressed speaker keeps role even without a name; whitespace-only role becomes None.
    assert topics.speaker_fields({"speaker_kind": "resident", "speaker_display_name": None,
                                  "speaker_role": "Resident"}) == (None, "Resident")
    assert topics.speaker_fields({"speaker_kind": "resident", "speaker_display_name": None,
                                  "speaker_role": "   "}) == (None, None)
    assert topics.speaker_fields(None) == (None, None)


def test_speaker_sql_reads_display_form_only():
    for sql in (topics._PASSAGE_SPEAKER_SQL, topics._TOPIC_PASSAGE_SPEAKER_SQL, topics._DC_PASSAGE_SPEAKER_SQL):
        assert "speaker_display_name IS NOT NULL" in sql and "name_tokens" not in sql
        assert "s.speaker_kind IS DISTINCT FROM 'suppressed'" in sql
        assert "meeting_passage_speaker_id" in sql and "meeting_speaker_intro_id" in sql
    assert "comment_source = 'passage_speaker'" in HIDDEN_PASSAGE_SQL
    assert "requested_action IN ('hide', 'remove')" in HIDDEN_PASSAGE_SQL
    assert "status IN ('pending', 'approved')" in HIDDEN_PASSAGE_SQL


def test_a_hide_clears_the_speaker_on_place_meetings():
    class _C:
        async def fetch(self, sql: str, *params: Any):
            if "speaker_claim" in sql:
                return [{"public_comment_id": "ps-p"}]
            return [{
                "passage_id": "p1", "speaker_kind": "resident", "speaker_display_name": "Jane Doe",
                "speaker_role": "Resident", "meeting_passage_speaker_id": "ps-p",
                "meeting_speaker_intro_id": "intro-p",
            }]

    found = asyncio.run(topics.place_meeting_speakers(_C(), [{"passage_id": "p1"}], False))
    assert found == {}


class _MentionConn:
    def __init__(self, intro_rows, hidden: list[str] | None = None):
        self.intro_rows = intro_rows
        self.hidden = set(hidden or [])

    async def fetch(self, sql: str, *params: Any):
        if "speaker_claim" in sql:
            asked = set(params[0] or [])
            return [{"public_comment_id": i} for i in self.hidden if i in asked]
        if "meeting_passage_speaker" in sql:
            return [r for r in self.intro_rows if r["data_center_meeting_mention_id"] in params[0]]
        return []


def _mention_rows():
    return [{"data_center_meeting_mention_id": "m1", "video_id": "v1"},
            {"data_center_meeting_mention_id": "m2", "video_id": "v2"},
            {"data_center_meeting_mention_id": "m3", "video_id": "v3"}]


def test_mentions_fall_back_to_self_introductions():
    rows = _mention_rows()
    conn = _MentionConn([
        {"data_center_meeting_mention_id": "m1", "speaker_kind": "resident", "speaker_display_name": "Sam Lee",
         "speaker_role": "Resident"},
        {"data_center_meeting_mention_id": "m2", "speaker_kind": "official", "speaker_display_name": "Walt Maddox",
         "speaker_role": "Mayor"},
    ])
    asyncio.run(data_centers._mention_extras(conn, rows))
    by = {r["data_center_meeting_mention_id"]: r for r in rows}
    assert by["m1"]["speaker_display_name"] == "Sam L." and by["m1"]["speaker_role"] == "Resident"
    assert by["m2"]["speaker_display_name"] == "Walt Maddox" and by["m2"]["speaker_role"] == "Mayor"
    assert "speaker_display_name" not in by["m3"]


def test_a_hide_request_clears_the_name_on_meeting_mentions():
    rows = _mention_rows()
    conn = _MentionConn([
        {"data_center_meeting_mention_id": "m1", "speaker_kind": "resident", "speaker_display_name": "Sam Lee",
         "speaker_role": "Resident", "meeting_passage_speaker_id": "ps-m1", "meeting_speaker_intro_id": "intro-m"},
        {"data_center_meeting_mention_id": "m2", "speaker_kind": "official", "speaker_display_name": "Walt Maddox",
         "speaker_role": "Mayor", "meeting_passage_speaker_id": "ps-m2", "meeting_speaker_intro_id": "intro-w"},
    ], hidden=["ps-m1"])
    asyncio.run(data_centers._mention_extras(conn, rows))
    by = {r["data_center_meeting_mention_id"]: r for r in rows}
    assert "speaker_display_name" not in by["m1"]
    assert by["m2"]["speaker_display_name"] == "Walt Maddox" and by["m2"]["speaker_role"] == "Mayor"


def test_mentions_survive_a_missing_speaker_table():
    class _Err(_MentionConn):
        async def fetch(self, sql: str, *params: Any):
            if "meeting_passage_speaker" in sql:
                raise asyncpg.exceptions.UndefinedTableError("missing")
            return []

    rows = _mention_rows()
    asyncio.run(data_centers._mention_extras(_Err([]), rows))
    assert all("speaker_display_name" not in r for r in rows)
