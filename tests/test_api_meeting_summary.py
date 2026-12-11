"""GET /api/meeting/{id} carries the summary shown under the video, and /by-video/{video_id} finds the page (#3090)."""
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
    def __init__(self, meeting: dict, op_summary: str | None = None, op_error: bool = False, by_video: int | None = None):
        self.meeting, self.op_summary, self.op_error, self.by_video = meeting, op_summary, op_error, by_video
        self.sql: list[str] = []

    async def fetchrow(self, sql: str, *params: Any):
        self.sql.append(sql)
        if "event_analysis_provenance" in sql:
            return None
        if "meeting_openpublica" in sql:
            if self.op_error:
                raise RuntimeError("relation meeting_openpublica does not exist")
            return {"summary": self.op_summary} if self.op_summary is not None else None
        return self.meeting

    async def fetch(self, sql: str, *params: Any):
        return []

    async def fetchval(self, sql: str, *params: Any):
        self.sql.append(sql)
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
    # Our own summary wins, so Open Publica isn't even asked.
    assert not any("meeting_openpublica" in s for s in conn.sql)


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
