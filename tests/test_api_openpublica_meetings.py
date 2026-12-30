"""GET /api/openpublica/meetings… (#2191): Open Publica meetings, summaries and on-demand transcripts.

The DB layer and the upstream transcript fetch are mocked; rows are test stand-ins shaped like
public.meeting_openpublica, not warehouse figures.
"""

from __future__ import annotations

import asyncio
import gzip
import json
from datetime import date
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api.routes import openpublica_meetings as op

MID = "6b0cc4544a5f01856079990a"


class _Conn:
    def __init__(self, rows=None, total=None):
        self.rows = rows or []
        self.total = total if total is not None else len(self.rows)
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql, *params):
        self.calls.append((sql, params))
        return self.rows

    async def fetchval(self, sql, *params):
        self.calls.append((sql, params))
        return self.total

    async def fetchrow(self, sql, *params):
        self.calls.append((sql, params))
        return self.rows[0] if self.rows else None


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


def _row(**kw: Any) -> dict[str, Any]:
    base = dict(
        meeting_id=MID, title="City Council Meeting - November 24, 2026", meeting_date=date(2026, 11, 24),
        body_name="City Council", jurisdiction_id="0177256", jurisdiction_name="Townsville",
        jurisdiction_type="city", state_code="AL", state_name="Alabama",
        summary="# City Council\n\nThe council heard from resident John Smith of 412 Elm Street.\n\n- **Budget** passed.",
        topics=json.dumps([{"topic": "Budget", "conversation_percentage": 10},
                           {"topic": "Housing", "conversation_percentage": 40}]),
        video_id="55VBttrpjRM", source_url="https://www.youtube.com/watch?v=55VBttrpjRM",
        openpublica_url=f"https://www.openpublica.com/meetings/{MID}", in_our_archive=False, our_event_meeting_id=None,
        video_url=None, thumbnail_url=None, duration_seconds=1028.6,
        transcript_url="https://openpublica.s3.us-west-2.amazonaws.com/transcriptions/x/y.json",
    )
    base.update(kw)
    return base


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(op, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(op, "_MIN_INTERVAL_S", 0.0)

    async def no_officials():
        return None

    monkeypatch.setattr("api.privacy_redaction.ensure_officials", no_officials)

    def _get(conn: _Conn, path: str, params: dict[str, Any] | None = None) -> httpx.Response:
        async def pool():
            return _Pool(conn)

        monkeypatch.setattr(op, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(op.router, prefix="/api")

        async def go():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.get(path, params=params or {})

        return asyncio.run(go())

    return _get


def test_list_credits_open_publica_and_redacts_names(client) -> None:
    conn = _Conn([_row()])
    r = client(conn, "/api/openpublica/meetings", {"jurisdiction_id": "0177256"})
    assert r.status_code == 200
    body = r.json()
    item = body["items"][0]
    assert item["openpublica_url"].endswith(MID)
    assert "Open Publica" in body["attribution"]
    assert "John Smith" not in item["summary_preview"]
    assert "412 Elm" not in item["summary_preview"]
    assert [t["topic"] for t in item["topics"]] == ["Housing", "Budget"]
    sql, params = conn.calls[0]
    assert "in_our_archive" not in sql and "0177256" in params  # places and recordings we have too


def test_list_can_exclude_ours(client) -> None:
    conn = _Conn([])
    client(conn, "/api/openpublica/meetings", {"exclude_ours": "true"})
    assert "NOT m.in_our_archive" in conn.calls[0][0]


def test_by_video_links_our_meeting(client) -> None:
    conn = _Conn([_row(in_our_archive=True, our_event_meeting_id=4321)])
    body = client(conn, "/api/openpublica/meetings/by-video/55VBttrpjRM").json()
    assert body["our_event_meeting_id"] == 4321 and body["meeting_id"] == MID
    assert "John Smith" not in body["summary"]
    assert all(params == ("55VBttrpjRM",) for _sql, params in conn.calls)


def test_by_video_finds_the_copy_by_meeting_key_first(client) -> None:
    # #3218: Open Publica's copy of the same meeting comes from meeting_source_map (same recording, clip or spoken
    # lines), so a YouTube meeting they didn't name as their source still shows their summary.
    conn = _Conn([_row()])
    body = client(conn, "/api/openpublica/meetings/by-video/g6umyGE8XoI").json()
    assert body["meeting_id"] == MID
    assert "meeting_source_map" in conn.calls[0][0] and conn.calls[0][1] == ("g6umyGE8XoI",)


def test_by_video_unknown_is_null(client) -> None:
    assert client(_Conn([]), "/api/openpublica/meetings/by-video/55VBttrpjRM").json() is None
    assert client(_Conn([_row()]), "/api/openpublica/meetings/by-video/bad").json() is None


def test_list_empty_is_zero(client) -> None:
    body = client(_Conn([], total=0), "/api/openpublica/meetings").json()
    assert body["items"] == [] and body["pagination"]["total"] == 0


def test_detail_summary_is_redacted_and_labelled(client) -> None:
    body = client(_Conn([_row()]), f"/api/openpublica/meetings/{MID}").json()
    assert "John Smith" not in body["summary"] and "John S." in body["summary"]
    assert body["transcript_available"] is True
    assert "official record is authoritative" in body["attribution"]


def test_detail_rejects_bad_id(client) -> None:
    assert client(_Conn([_row()]), "/api/openpublica/meetings/not-an-id").status_code == 404


def test_transcript_drops_speaker_names_and_caches(client, monkeypatch, tmp_path) -> None:
    calls: list[str] = []

    async def fake_fetch(url):
        calls.append(url)
        return {
            "speaker_names": {"1": "Jane Q Resident"},
            "segments": [
                {"start": 0.0, "end": 2.0, "speaker": 1, "text": " My name is Jane Doe and I live at 9 Oak Street."},
                {"start": 2.0, "end": 3.0, "speaker": 2, "text": "   "},
            ],
        }

    monkeypatch.setattr(op, "_fetch_upstream", fake_fetch)
    conn = _Conn([_row()])
    first = client(conn, f"/api/openpublica/meetings/{MID}/transcript")
    assert first.status_code == 200
    text = json.dumps(first.json())
    assert "Jane Q Resident" not in text and "speaker_names" not in text
    seg = first.json()["segments"]
    assert len(seg) == 1 and seg[0]["speaker"] == "Speaker 1"
    assert "Jane Doe" not in seg[0]["text"] and "9 Oak Street" not in seg[0]["text"]
    cached = json.loads(gzip.open(tmp_path / f"{MID}.json.gz", "rt").read())
    assert "Jane Q Resident" not in json.dumps(cached)

    client(conn, f"/api/openpublica/meetings/{MID}/transcript")
    assert len(calls) == 1  # second view served from cache


def test_transcript_only_fetches_open_publica_hosts(client) -> None:
    r = client(_Conn([_row(transcript_url="https://evil.example.com/t.json")]),
               f"/api/openpublica/meetings/{MID}/transcript")
    assert r.status_code == 404


@pytest.mark.parametrize(
    "url,ok",
    [
        ("https://openpublica.s3.us-west-2.amazonaws.com/transcriptions/a.json", True),
        ("https://api.openpublica.com/v1/x", True),
        ("http://openpublica.s3.us-west-2.amazonaws.com/a.json", False),
        ("https://openpublica.com.evil.net/a.json", False),
        ("https://other-bucket.s3.amazonaws.com/a.json", False),
        (None, False),
    ],
)
def test_allowed_transcript_url(url, ok) -> None:
    assert op.allowed_transcript_url(url) is ok


def test_summary_preview_strips_markdown() -> None:
    assert op.summary_preview("# T\n\n- **Budget** passed.\n") == "Budget passed."
    long = "word " * 200
    assert op.summary_preview(long).endswith("…")


def test_recent_list_openpublica_leg_is_opt_in() -> None:
    from api.routes import meeting_browse as mb

    _, plain, _ = mb._recent_union_sql("AL", None, None)
    assert "meeting_openpublica" not in plain
    _, with_op, params = mb._recent_union_sql("AL", "Townsville", None, include_openpublica=True)
    # #5709: the day every copy of the meeting shares, for the card and for "never a future date".
    assert "COALESCE(k.meeting_date, m.meeting_date) AS held_on" in with_op
    assert "k.source_id = 'openpublica:' || m.meeting_id" in with_op
    assert "o.held_on AS meeting_date" in with_op and "o.held_on <= current_date" in with_op and "o.meeting_date" not in with_op
    assert "NOT o.in_our_archive" in with_op and "o.jurisdiction_id IS NOT NULL" in with_op
    assert params == ["AL", "%Townsville%"]


def test_recent_card_for_openpublica_links_its_page() -> None:
    from api.routes import meeting_browse as mb

    row = dict(
        analyzed=False, event_meeting_id=None, meeting_title="Council", jurisdiction_name="Townsville",
        city="Townsville", state_code="AL", state="Alabama", meeting_date=date(2026, 11, 24), decision_count=0,
        question_count=0, video_id=None, video_url="https://town.granicus.com/x", evidence=None,
        evidence_label=None, evidence_start_seconds=None, op_meeting_id=MID,
        op_url=f"https://www.openpublica.com/meetings/{MID}",
    )

    class _Row(dict):
        def keys(self):  # asyncpg.Record-like
            return super().keys()

    card = mb._build_card(_Row(row))
    assert card.source == "openpublica" and card.openpublica_meeting_id == MID
    assert card.meeting_id is None and card.decision_count == 0


def test_search_never_matches_the_unredacted_summary(client) -> None:
    """The summary is redacted on the way out, so matching it would let a search for a private name find a meeting."""
    conn = _Conn()
    client(conn, "/api/openpublica/meetings", {"q": "John Smith"})
    sql = str(conn.__dict__)
    assert "m.title ILIKE" in sql
    assert "m.summary ILIKE" not in sql
