"""GET /api/meeting/{id} carries the summary shown under the video, /{id}/turns the speaker-turn transcript, and
/by-video/{video_id} finds the page (#3090)."""
from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

import httpx
from fastapi import FastAPI

from api.routes import meetings as m

BASE = {
    "event_meeting_id": 3765, "c1_event_id": "c1-3765", "body_name": "Planning and Zoning Commission",
    "jurisdiction_name": "Baldwin County", "jurisdiction_type": "county", "state": "Alabama", "state_code": "AL",
    "meeting_date": "2026-03-05", "video_id": "lyDaKVSvZD8", "meeting_type": None,
}


class _Conn:
    def __init__(
        self,
        meeting: dict | None,
        op_summary: str | None = None,
        op_error: bool = False,
        by_video: int | None = None,
        claude: dict | None = None,
        has_turns: bool = False,
        turns: list[dict] | None = None,
        pass2_error: bool = False,
        key: str | None = None,
        map_error: bool = False,
        op_topics: str = "[]",
    ):
        self.key, self.map_error, self.op_topics = key, map_error, op_topics
        self.meeting, self.op_summary, self.op_error, self.by_video = meeting, op_summary, op_error, by_video
        self.claude, self.has_turns, self.turns, self.pass2_error = claude, has_turns, turns or [], pass2_error
        self.sql: list[str] = []

    async def fetchrow(self, sql: str, *params: Any):
        self.sql.append(sql)
        if "event_analysis_provenance" in sql or "transcribed_meeting" in sql:
            return None
        if "FROM meeting_reading" in sql:
            if self.pass2_error:
                raise RuntimeError("relation meeting_reading does not exist")
            return self.claude
        if "meeting_openpublica" in sql:
            if "meeting_source_map" in sql and self.map_error:
                raise RuntimeError("relation meeting_source_map does not exist")
            if self.op_error:
                raise RuntimeError("relation meeting_openpublica does not exist")
            if self.op_summary is None:
                return None
            return {"meeting_id": "6a5d54cd439b9faf41408925", "title": "Birmingham City Council Regular Meeting",
                    "meeting_date": datetime(2026, 4, 28).date(), "summary": self.op_summary, "topics": self.op_topics,
                    "openpublica_url": "https://www.openpublica.com/meetings/6a5d54cd439b9faf41408925"}
        return self.meeting

    async def fetch(self, sql: str, *params: Any):
        self.sql.append(sql)
        if "FROM meeting_reading_turn" in sql:
            if self.pass2_error:
                raise RuntimeError("relation meeting_reading_turn does not exist")
            return self.turns
        return []

    async def fetchval(self, sql: str, *params: Any):
        self.sql.append(sql)
        if "meeting_reading_turn" in sql:
            if self.pass2_error:
                raise RuntimeError("relation meeting_reading_turn does not exist")
            return self.has_turns
        if "meeting_source_map" in sql:
            if self.map_error:
                raise RuntimeError("relation meeting_source_map does not exist")
            return self.key
        return self.by_video


class _Acq:
    def __init__(self, c):
        self.c = c

    async def __aenter__(self):
        return self.c

    async def __aexit__(self, *a):
        return False


class _Pool:
    def __init__(self, c):
        self.c = c

    def acquire(self):
        return _Acq(self.c)


def _get(monkeypatch, conn: _Conn, path: str = "/api/meeting/3765") -> httpx.Response:
    async def pool():
        return _Pool(conn)

    async def no_type(_conn):
        return False

    monkeypatch.setattr(m, "get_db_pool", pool)
    monkeypatch.setattr(m, "meeting_type_available", no_type)
    monkeypatch.setattr(m, "meeting_type_by_video_sql", lambda *_a, **_k: "NULL::text AS meeting_type")

    async def no_officials():
        return None

    monkeypatch.setattr(m, "ensure_officials", no_officials)
    app = FastAPI()
    app.include_router(m.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(path)

    return asyncio.run(go())


def test_our_meeting_summary_comes_first(monkeypatch) -> None:
    row = {**BASE, "meeting_summary": "  The commission heard two rezoning requests.  ",
           "source_ai_model": "gemini-2.5-flash-lite", "extracted_at": datetime(2026, 5, 27, 22, 1, 18)}
    conn = _Conn(row, op_summary="Open Publica text")
    body = _get(monkeypatch, conn).json()
    assert body["summary"] == {
        "text": "The commission heard two rezoning requests.",
        "source": "event_meeting",
        "model": "gemini-2.5-flash-lite",
        "made_at": "2026-05-27T22:01:18",
    }
    assert body["transcript_kind"] == "captions"
    # Our own summary wins; Open Publica's copy rides along for "Summary from OpenPublica" (#3218).
    assert body["openpublica"]["summary"] == "Open Publica text"


def test_open_publica_summary_when_we_have_none(monkeypatch) -> None:
    row = {**BASE, "meeting_summary": "", "source_ai_model": None, "extracted_at": None}
    body = _get(monkeypatch, _Conn(row, op_summary="## Summary\nThe board adopted the budget.")).json()
    assert body["summary"] == {
        "text": "## Summary\nThe board adopted the budget.", "source": "openpublica", "model": None, "made_at": None,
    }


def test_no_summary_is_null_not_invented(monkeypatch) -> None:
    row = {**BASE, "meeting_summary": None, "source_ai_model": "gemini-2.5-flash-lite", "extracted_at": None}
    body = _get(monkeypatch, _Conn(row, op_summary=None)).json()
    assert body["summary"] is None
    assert body["transcript_kind"] == "captions"


def test_open_publica_lookup_failure_never_fails_the_meeting(monkeypatch) -> None:
    row = {**BASE, "meeting_summary": None, "source_ai_model": None, "extracted_at": None}
    r = _get(monkeypatch, _Conn(row, op_error=True))
    assert r.status_code == 200
    assert r.json()["summary"] is None


def test_rows_without_summary_columns_still_load(monkeypatch) -> None:
    # A serving copy that predates the summary columns: the meeting still loads, with no summary.
    r = _get(monkeypatch, _Conn(dict(BASE)))
    assert r.status_code == 200 and r.json()["summary"] is None


def test_by_video_finds_the_meeting_page(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(BASE, by_video=3765), "/api/meeting/by-video/lyDaKVSvZD8")
    assert r.status_code == 200
    assert r.json() == {"video_id": "lyDaKVSvZD8", "event_meeting_id": 3765}


def test_by_video_404_when_no_meeting(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(BASE, by_video=None), "/api/meeting/by-video/noSuchVideo")
    assert r.status_code == 404


def test_by_video_rejects_odd_ids_without_a_query(monkeypatch) -> None:
    conn = _Conn(BASE, by_video=1)
    r = _get(monkeypatch, conn, "/api/meeting/by-video/bad%20id!")
    assert r.status_code == 404 and conn.sql == []


def test_by_video_prefers_the_row_with_a_summary() -> None:
    sql = " ".join(m._MEETING_BY_VIDEO_SQL.split())
    assert "ORDER BY (NULLIF(btrim(meeting_summary), '') IS NOT NULL) DESC, event_meeting_id" in sql


CLAUDE = {"summary_text": "  The council approved the data center rezoning 4 to 1.  ", "model": "claude-haiku-4-5",
          "read_at": datetime(2026, 12, 11, 8, 0, 0)}


def test_claude_pass2_summary_comes_first(monkeypatch) -> None:
    row = {**BASE, "meeting_summary": "Our summary.", "source_ai_model": "gemini-2.5-flash-lite",
           "extracted_at": datetime(2026, 5, 27, 22, 1, 18)}
    conn = _Conn(row, op_summary="Open Publica text", claude=CLAUDE, has_turns=True)
    body = _get(monkeypatch, conn).json()
    assert body["summary"] == {
        "text": "The council approved the data center rezoning 4 to 1.",
        "source": "claude_pass2",
        "model": "claude-haiku-4-5",
        "made_at": "2026-12-11T08:00:00",
    }
    assert body["transcript_kind"] == "speaker_turns"
    assert body["openpublica"]["summary"] == "Open Publica text"


def test_blank_claude_summary_falls_back_to_ours(monkeypatch) -> None:
    row = {**BASE, "meeting_summary": "Our summary.", "source_ai_model": None, "extracted_at": None}
    body = _get(monkeypatch, _Conn(row, claude={"summary_text": "  ", "model": "m", "read_at": None})).json()
    assert body["summary"]["source"] == "event_meeting"
    assert body["transcript_kind"] == "captions"


def test_claude_missing_falls_back_to_open_publica(monkeypatch) -> None:
    row = {**BASE, "meeting_summary": None, "source_ai_model": None, "extracted_at": None}
    body = _get(monkeypatch, _Conn(row, op_summary="Their summary.", claude=None)).json()
    assert body["summary"]["source"] == "openpublica"


def test_pass2_tables_missing_never_fail_the_meeting(monkeypatch) -> None:
    row = {**BASE, "meeting_summary": "Our summary.", "source_ai_model": None, "extracted_at": None}
    r = _get(monkeypatch, _Conn(row, pass2_error=True))
    assert r.status_code == 200
    assert r.json()["summary"]["source"] == "event_meeting"
    assert r.json()["transcript_kind"] == "captions"


TURNS = [
    {"turn_id": "T1", "start_seconds": 34, "end_seconds": 36, "speaker_label": "s1:S1", "speaker_role": "official",
     "speaker_display": "Sam Smith", "text": "I call to order the regular meeting."},
    {"turn_id": "T2", "start_seconds": 36, "end_seconds": 50, "speaker_label": "s1:S4", "speaker_role": "public",
     "speaker_display": "Jane D.", "text": None},
    {"turn_id": "T3", "start_seconds": 50, "end_seconds": None, "speaker_label": "s1:S5", "speaker_role": "S3",
     "speaker_display": None, "text": "The water worries me."},
]


def test_turns_in_order_with_held_back_text_null(monkeypatch) -> None:
    conn = _Conn(dict(BASE), turns=TURNS)
    r = _get(monkeypatch, conn, "/api/meeting/3765/turns")
    assert r.status_code == 200
    body = r.json()
    assert [t["turn_id"] for t in body] == ["T1", "T2", "T3"]
    assert body[0] == {"turn_id": "T1", "start_seconds": 34, "end_seconds": 36, "speaker_label": "s1:S1",
                       "speaker_role": "official", "speaker_display": "Sam Smith",
                       "text": "I call to order the regular meeting."}
    assert body[1]["text"] is None and body[1]["speaker_display"] == "Jane D."
    # An odd role is a private person ("unknown"), never passed through.
    assert body[2]["speaker_role"] == "unknown" and body[2]["end_seconds"] is None
    turns_sql = next(s for s in conn.sql if "meeting_reading_turn" in s)
    assert "FROM meeting_reading_turn" in turns_sql and "turn_text" not in turns_sql


def test_turns_school_board_holds_back_private_speakers(monkeypatch) -> None:
    meeting = {**BASE, "jurisdiction_name": "Tuscaloosa City Schools", "body_name": "Board of Education"}
    body = _get(monkeypatch, _Conn(meeting, turns=TURNS), "/api/meeting/3765/turns").json()
    assert body[0]["speaker_display"] == "Sam Smith" and body[0]["text"]
    # A resident at a school board may be a student: no name and no words.
    assert body[1]["speaker_display"] is None
    assert body[2]["speaker_role"] == "unknown" and body[2]["text"] is None


def test_turns_empty_when_not_read_or_not_published(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(dict(BASE)), "/api/meeting/3765/turns").json() == []
    r = _get(monkeypatch, _Conn(dict(BASE), pass2_error=True), "/api/meeting/3765/turns")
    assert r.status_code == 200 and r.json() == []


def test_turns_404_for_unknown_meeting(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(None), "/api/meeting/999999/turns").status_code == 404


# --- #3218: one meeting page, with Open Publica's summary under ours -----------------------------------------------


def test_open_publica_copy_rides_under_the_claude_summary(monkeypatch) -> None:
    row = {**BASE, "meeting_summary": None, "source_ai_model": None, "extracted_at": None}
    topics = '[{"topic": "Zoning", "conversation_percentage": 10}, {"topic": "Data centers", "conversation_percentage": 40}]'
    conn = _Conn(row, op_summary="## Summary\nThe council deferred the data center ordinance.", claude=CLAUDE,
                 op_topics=topics)
    body = _get(monkeypatch, conn).json()
    assert body["summary"]["source"] == "claude_pass2"
    op = body["openpublica"]
    assert op["openpublica_url"] == "https://www.openpublica.com/meetings/6a5d54cd439b9faf41408925"
    assert op["meeting_date"] == "2026-04-28"
    assert [t["topic"] for t in op["topics"]] == ["Data centers", "Zoning"]
    # The copy is found by meeting_key first.
    assert any("meeting_source_map" in s and "k.meeting_key = (SELECT meeting_key" in s for s in conn.sql)


def test_open_publica_copy_falls_back_to_their_source_video(monkeypatch) -> None:
    row = {**BASE, "meeting_summary": "Our summary.", "source_ai_model": None, "extracted_at": None}
    conn = _Conn(row, op_summary="Their text", map_error=True)
    body = _get(monkeypatch, conn).json()
    assert body["summary"]["source"] == "event_meeting"
    assert body["openpublica"]["summary"] == "Their text"


def test_no_open_publica_copy_is_null(monkeypatch) -> None:
    row = {**BASE, "meeting_summary": "Our summary.", "source_ai_model": None, "extracted_at": None}
    body = _get(monkeypatch, _Conn(row, op_summary=None)).json()
    assert body["openpublica"] is None


def test_open_publica_id_resolves_to_its_youtube_meeting_page(monkeypatch) -> None:
    conn = _Conn(BASE, by_video=4014, key="g6umyGE8XoI")
    r = _get(monkeypatch, conn, "/api/meeting/by-video/openpublica:6a5d54cd439b9faf41408925")
    assert r.status_code == 200
    assert r.json() == {"video_id": "g6umyGE8XoI", "event_meeting_id": 4014}


def test_open_publica_id_merged_onto_a_video_without_a_page_goes_to_the_video(monkeypatch) -> None:
    conn = _Conn(BASE, by_video=None, key="f5v1aF_9h4o")
    r = _get(monkeypatch, conn, "/api/meeting/by-video/openpublica:6a5edb0ced023225c82786d2")
    assert r.status_code == 200
    assert r.json() == {"video_id": "f5v1aF_9h4o", "event_meeting_id": None}


def test_unmatched_open_publica_id_stays_on_its_own_page(monkeypatch) -> None:
    conn = _Conn(BASE, by_video=None, key="openpublica:6a5d4afe439b9faf414088e7")
    r = _get(monkeypatch, conn, "/api/meeting/by-video/openpublica:6a5d4afe439b9faf414088e7")
    assert r.status_code == 404


def test_a_later_part_of_a_meeting_keeps_its_own_page_3272(monkeypatch) -> None:
    """"Part 2" shares Part 1's meeting_key but is another recording: its link must not land on Part 1's page."""
    conn = _Conn(BASE, by_video=4014, key="g6umyGE8XoI")
    r = _get(monkeypatch, conn, "/api/meeting/by-video/part2Vid002")
    assert r.status_code == 200
    assert r.json()["video_id"] == "part2Vid002"
