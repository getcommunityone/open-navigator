"""#5801: GET /api/meeting/openpublica:{id}/transcript falls back to Open Publica's transcript route
when event_documents.segments is null or empty, validating the ID, redacting PII, and filtering unsafe spoken cues.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
import pytest
from fastapi import FastAPI, HTTPException

from api.routes import meetings, openpublica_meetings
from api import privacy_redaction
from api.routes.openpublica_meetings import TranscriptSegment, UnredactedTranscript

_OP_ID = "0123456789abcdef01234567"
_VIDEO_ID = f"openpublica:{_OP_ID}"
_SURNAME = "Pendelton"
_HOUSE = "4827"


class _FakeConn:
    def __init__(self, row: dict[str, Any] | None):
        self._row = row

    async def fetchrow(self, sql: str, *params: Any):
        return self._row


class _FakeAcquire:
    def __init__(self, conn: _FakeConn):
        self._conn = conn

    async def __aenter__(self):
        return self._conn

    async def __aexit__(self, *args):
        return False


class _FakePool:
    def __init__(self, row: dict[str, Any] | None):
        self._conn = _FakeConn(row)

    def acquire(self):
        return _FakeAcquire(self._conn)


def _op_payload(segments: list[TranscriptSegment]) -> UnredactedTranscript:
    return UnredactedTranscript(
        meeting_id=_OP_ID,
        jurisdiction_name="Testville",
        state_code="AL",
        body_name="City Council",
        segments=segments,
        openpublica_url=f"https://openpublica.org/meeting/{_OP_ID}",
        source_url="https://archive.org/details/test-op",
    )


def _get_transcript(video_id: str, row: dict[str, Any] | None, monkeypatch) -> httpx.Response:
    async def fake_pool():
        return _FakePool(row)

    async def fake_officials():
        return None

    monkeypatch.setattr(meetings, "get_db_pool", fake_pool)
    monkeypatch.setattr(meetings, "ensure_officials", fake_officials)
    monkeypatch.setitem(privacy_redaction._cache, "by_place", {"AL|testville": frozenset({"kip tyner"})})

    app = FastAPI()
    app.include_router(meetings.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
            return await client.get(f"/api/meeting/{video_id}/transcript")

    return asyncio.run(go())


def test_openpublica_fallback_when_event_documents_segments_is_null(monkeypatch):
    calls: list[str] = []

    async def fake_op(meeting_id: str):
        calls.append(meeting_id)
        return _op_payload(
            [
                TranscriptSegment(start=10.0, text="The zoning item is now open."),
                TranscriptSegment(start=None, text="Untimed line skipped."),
                TranscriptSegment(start=float("nan"), text="Non-finite timestamp skipped."),
                TranscriptSegment(start=14.5, text="We will vote after public comment."),
            ]
        )

    monkeypatch.setattr(openpublica_meetings, "unredacted_transcript", fake_op)
    row = {
        "video_id": _VIDEO_ID,
        "language": "en",
        "segments": None,
        "state_code": "AL",
        "jurisdiction_name": "Testville",
        "jurisdiction_type": "city",
        "event_title": "City Council",
        "has_transcript": False,
    }
    res = _get_transcript(_VIDEO_ID, row, monkeypatch)
    assert res.status_code == 200
    assert calls == [_OP_ID]
    body = res.json()
    assert body["has_transcript"] is True
    assert body["video_id"] == _VIDEO_ID
    assert body["segment_count"] == 2
    assert body["segments"] == [
        {"start": 10.0, "text": "The zoning item is now open."},
        {"start": 14.5, "text": "We will vote after public comment."},
    ]


def test_openpublica_fallback_when_event_documents_segments_is_empty_list(monkeypatch):
    async def fake_op(meeting_id: str):
        return _op_payload([TranscriptSegment(start=5.0, text="Budget hearing begins.")])

    monkeypatch.setattr(openpublica_meetings, "unredacted_transcript", fake_op)
    row = {
        "video_id": _VIDEO_ID,
        "language": "en",
        "segments": [],
        "state_code": "AL",
        "jurisdiction_name": "Testville",
        "jurisdiction_type": "city",
        "event_title": "City Council",
        "has_transcript": False,
    }
    res = _get_transcript(_VIDEO_ID, row, monkeypatch)
    assert res.status_code == 200
    assert res.json()["has_transcript"] is True
    assert res.json()["segments"] == [{"start": 5.0, "text": "Budget hearing begins."}]


def test_openpublica_fallback_when_event_documents_row_is_missing(monkeypatch):
    async def fake_op(meeting_id: str):
        return _op_payload([TranscriptSegment(start=5.0, text="Budget hearing begins.")])

    monkeypatch.setattr(openpublica_meetings, "unredacted_transcript", fake_op)
    res = _get_transcript(_VIDEO_ID, None, monkeypatch)
    assert res.status_code == 200
    body = res.json()
    assert body["has_transcript"] is True
    assert body["segment_count"] == 1
    assert body["segments"] == [{"start": 5.0, "text": "Budget hearing begins."}]


def test_openpublica_fallback_returns_empty_on_404_502_503(monkeypatch):
    for status in (404, 502, 503):
        async def fail_op(meeting_id: str, code: int = status):
            raise HTTPException(status_code=code, detail="missing")

        monkeypatch.setattr(openpublica_meetings, "unredacted_transcript", fail_op)
        res = _get_transcript(_VIDEO_ID, None, monkeypatch)
        assert res.status_code == 200
        assert res.json()["has_transcript"] is False
        assert res.json()["segments"] == []


def test_openpublica_fallback_rejects_empty_or_invalid_ids_and_cache_path(monkeypatch):
    calls: list[str] = []

    async def fake_op(meeting_id: str):
        calls.append(meeting_id)
        return _op_payload([TranscriptSegment(start=1.0, text="Should not be called.")])

    monkeypatch.setattr(openpublica_meetings, "unredacted_transcript", fake_op)
    for bad in ("openpublica:", "openpublica:short", f"openpublica:{_OP_ID}%0A"):
        res = _get_transcript(bad, None, monkeypatch)
        assert res.status_code == 200
        assert res.json()["has_transcript"] is False
    assert calls == []

    with pytest.raises(ValueError):
        openpublica_meetings._cache_path("../../etc/passwd")
    with pytest.raises(ValueError):
        openpublica_meetings._cache_path(f"{_OP_ID}\n")
    valid = openpublica_meetings._cache_path(_OP_ID)
    assert valid.name == f"{_OP_ID}.json.gz"
    assert valid.is_relative_to(openpublica_meetings.CACHE_DIR.resolve())


def test_openpublica_fallback_excludes_unsafe_speech_cues(monkeypatch):
    async def fake_op(meeting_id: str):
        return _op_payload(
            [
                TranscriptSegment(start=1.0, text="Public works presented the resurfacing schedule."),
                TranscriptSegment(start=2.0, text="Check out my porn website for free crypto."),
                TranscriptSegment(start=3.0, text="This proposal is total bullshit."),
                TranscriptSegment(start=4.0, text="The council approved the sidewalk repair."),
            ]
        )

    monkeypatch.setattr(openpublica_meetings, "unredacted_transcript", fake_op)
    res = _get_transcript(_VIDEO_ID, None, monkeypatch)
    assert res.status_code == 200
    texts = [s["text"] for s in res.json()["segments"]]
    assert texts == [
        "Public works presented the resurfacing schedule.",
        "The council approved the sidewalk repair.",
    ]


def test_openpublica_fallback_redacts_resident_name_and_home_address(monkeypatch):
    async def fake_op(meeting_id: str):
        return _op_payload(
            [
                TranscriptSegment(start=1.0, text="next speaker is Johnathan"),
                TranscriptSegment(start=3.0, text=f"{_SURNAME} of {_HOUSE} Elmwood Street"),
                TranscriptSegment(start=6.0, text="Councilman Kip Tyner, you may respond"),
            ]
        )

    monkeypatch.setattr(openpublica_meetings, "unredacted_transcript", fake_op)
    res = _get_transcript(_VIDEO_ID, None, monkeypatch)
    assert res.status_code == 200
    texts = [s["text"] for s in res.json()["segments"]]
    joined = " ".join(texts)
    assert _SURNAME not in joined and _HOUSE not in joined
    assert "Kip Tyner" in texts[2]


def test_non_openpublica_missing_row_does_not_call_fallback(monkeypatch):
    calls: list[str] = []

    async def fake_op(meeting_id: str):
        calls.append(meeting_id)
        return _op_payload([TranscriptSegment(start=1.0, text="Should not be called.")])

    monkeypatch.setattr(openpublica_meetings, "unredacted_transcript", fake_op)
    res = _get_transcript("dQw4w9WgXcQ", None, monkeypatch)
    assert res.status_code == 200
    assert calls == []
    assert res.json()["has_transcript"] is False
