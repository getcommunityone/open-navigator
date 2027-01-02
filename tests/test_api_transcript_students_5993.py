"""#5993: our own transcript of a school's meeting hides a student's first name on its own. Names and places are made up."""

from __future__ import annotations

import asyncio
import threading
from typing import Any

import pytest

from api import privacy_redaction
from api.routes import meetings
from core_lib.privacy import default_redactor

SAID = [
    "Next we hear about Emily and her science project.",
    "Madison sang at church on Sunday.",
    "Thank you Ana Sample for the report.",
    "next speaker is Johnathan",
    "Pendelton of 4827 Elmwood Street",
]


@pytest.fixture
def transcript(monkeypatch):
    async def loaded() -> None:
        return None

    monkeypatch.setattr(meetings, "ensure_officials", loaded)
    monkeypatch.setitem(privacy_redaction._cache, "by_place", {"AL|testville": frozenset({"ana sample"})})
    monkeypatch.setitem(privacy_redaction._cache, "by_state", {})

    def read(texts: list[str], **over: Any) -> meetings.MeetingTranscript:
        row = {
            "video_id": "abcdefghijk", "language": "en", "has_transcript": True, "state_code": "AL", "jurisdiction_name": "Testville",
            "jurisdiction_type": "city", "event_title": "Regular Meeting",
            "segments": [{"start": float(n), "text": t} for n, t in enumerate(texts)], **over,
        }  # fmt: skip

        class Conn:
            async def fetchrow(self, *_: Any):
                return row

            async def __aenter__(self):
                return self

            async def __aexit__(self, *_: Any):
                return False

            def acquire(self):
                return self

        async def pool():
            return Conn()

        monkeypatch.setattr(meetings, "get_db_pool", pool)
        return asyncio.run(meetings.get_meeting_transcript("abcdefghijk"))

    return read


@pytest.mark.parametrize("school", [{"jurisdiction_type": "school_district"}, {"event_title": "School Board Meeting"}])
def test_a_schools_meeting_hides_a_first_name_on_its_own(transcript, school) -> None:
    answer = transcript(SAID, **school)
    said = {c.start: c.text for c in answer.segments}
    assert said[0.0] == "Next we hear about a student and her science project."
    assert 1.0 not in said  # it ties a faith to a child, so the whole line goes
    assert said[2.0] == "Thank you Ana Sample for the report."  # the place's own official
    assert answer.segment_count == len(answer.segments) and answer.has_transcript
    everything = " ".join(said.values())
    assert not any(w in everything for w in ("Emily", "Madison", "Johnathan", "Pendelton", "4827"))


def test_a_citys_meeting_keeps_first_names(transcript) -> None:
    answer = transcript(SAID)
    assert [c.text for c in answer.segments][:3] == SAID[:3]
    # A name split over two lines is still found.
    assert "Pendelton" not in " ".join(c.text for c in answer.segments)


def test_the_filter_runs_once_and_off_the_event_loop(transcript, monkeypatch) -> None:
    ran: list[bool] = []
    real = type(default_redactor()).redact_segments

    def spy(self, *a: Any, **k: Any) -> Any:
        ran.append(threading.current_thread() is threading.main_thread())
        return real(self, *a, **k)

    monkeypatch.setattr(type(default_redactor()), "redact_segments", spy)
    transcript(SAID)
    assert ran == [False]


def test_a_transcript_with_nothing_left_says_it_has_none(transcript) -> None:
    answer = transcript(["Madison sang at church on Sunday."], jurisdiction_type="school_district")
    assert (answer.has_transcript, answer.segment_count, answer.segments) == (False, 0, [])
