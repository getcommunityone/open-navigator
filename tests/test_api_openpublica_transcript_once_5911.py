"""#5911: an Open Publica transcript on the meeting page is filtered once, in a thread, with what both sources know of its place.

Names, places and words are made up.
"""

from __future__ import annotations

import asyncio
import threading
from typing import Any

import pytest

from api import privacy_redaction
from api.routes import meetings, openpublica_meetings
from core_lib.privacy import default_redactor, served

OP_ID = "0123456789abcdef01234567"


class _Conn:
    """Answers the meeting row to ``event_documents`` and the Open Publica row to ``meeting_openpublica``."""

    def __init__(self, documents: dict[str, Any] | None, op: dict[str, Any]):
        self.documents, self.op, self.sql = documents, op, []

    async def fetchrow(self, sql: str, *_: Any) -> dict[str, Any] | None:
        self.sql.append(sql)
        return self.documents if "public.event_documents" in sql else self.op

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_: Any):
        return False

    def acquire(self):
        return self


@pytest.fixture
def transcript(monkeypatch):
    async def loaded() -> None:
        return None

    monkeypatch.setattr(meetings, "ensure_officials", loaded)
    monkeypatch.setattr(privacy_redaction, "ensure_officials", loaded)
    monkeypatch.setitem(privacy_redaction._cache, "by_place", {"AL|testville": frozenset({"ana sample"})})
    monkeypatch.setitem(privacy_redaction._cache, "by_state", {})

    def read(texts: list[str], documents: dict[str, Any] | None, **op: Any) -> tuple[list[str], _Conn]:
        row = {
            "meeting_id": OP_ID, "jurisdiction_name": None, "jurisdiction_type": None, "state_code": None, "body_name": None,
            "transcript_url": None, "openpublica_url": "https://example.org/m", "source_url": None, **op,
        }  # fmt: skip
        conn = _Conn(documents, row)

        async def pool():
            return conn

        monkeypatch.setattr(meetings, "get_db_pool", pool)
        monkeypatch.setattr(openpublica_meetings, "get_db_pool", pool)
        cues = [{"start": float(n), "end": None, "speaker": "Speaker 1", "text": t} for n, t in enumerate(texts)]
        monkeypatch.setattr(openpublica_meetings, "_read_cache", lambda _: cues)
        answer = asyncio.run(meetings.get_meeting_transcript(f"openpublica:{OP_ID}"))
        return [s.text for s in answer.segments], conn

    return read


def _documents(**over: Any) -> dict[str, Any]:
    return {
        "video_id": f"openpublica:{OP_ID}", "language": "en", "segments": None, "state_code": "AL",
        "jurisdiction_name": "Testville", "jurisdiction_type": "city", "event_title": "Regular Meeting", "has_transcript": False, **over,
    }  # fmt: skip


SAID = ["Next we hear about Emily and her science project.", "Madison sang at church on Sunday.", "Thank you all for coming."]


@pytest.mark.parametrize("source", ["event_documents", "open_publica"])
def test_a_school_district_known_only_by_its_type_hides_a_students_first_name(transcript, source) -> None:
    """No school word in the name, title or body: only one source's jurisdiction_type says what it is."""
    kind = {"jurisdiction_type": "school_district"}
    documents = _documents(**(kind if source == "event_documents" else {"jurisdiction_type": None}))
    texts, conn = transcript(SAID, documents, **(kind if source == "open_publica" else {}))
    # The second line ties a faith to a child, so the whole line goes.
    assert texts == ["Next we hear about a student and her science project.", "Thank you all for coming."]
    assert any("m.jurisdiction_type" in sql for sql in conn.sql if "meeting_openpublica" in sql)


def test_a_city_meeting_keeps_first_names(transcript) -> None:
    texts, _ = transcript(SAID[:1], _documents())
    assert texts == SAID[:1]


def test_the_officials_come_from_the_place_event_documents_knows(transcript) -> None:
    """Open Publica has no place here. The first pass used to shorten the official's name before the place was known."""
    texts, _ = transcript(["Thank you Ana Sample for the report."], _documents())
    assert texts == ["Thank you Ana Sample for the report."]


def test_the_words_are_filtered_once_and_off_the_event_loop(transcript, monkeypatch) -> None:
    ran: list[str] = []
    redactor = type(default_redactor())
    for name in ("redact", "redact_segments"):
        real = getattr(redactor, name)

        def spy(self, *a: Any, _real: Any = real, _name: str = name, **k: Any) -> Any:
            ran.append(f"{_name} {'on' if threading.current_thread() is threading.main_thread() else 'off'} the loop")
            return _real(self, *a, **k)

        monkeypatch.setattr(redactor, name, spy)
    texts, _ = transcript(["next speaker is Johnathan", "Pendelton of 4827 Elmwood Street"], _documents())
    assert ran == ["redact_segments off the loop"]
    # One text over both lines, so a name split between them is still found.
    assert "Pendelton" not in " ".join(texts) and "4827" not in " ".join(texts)


def test_open_publicas_own_route_still_filters_and_serves_no_new_field(transcript) -> None:
    transcript(SAID, _documents(), jurisdiction_name="Testville", state_code="AL", jurisdiction_type="school_district")
    answer = asyncio.run(openpublica_meetings.get_openpublica_transcript(OP_ID))
    assert answer.segments[0].text == "Next we hear about a student and her science project."
    assert "jurisdiction_type" not in answer.model_dump()


def test_cues_follow_the_rules_of_one_text() -> None:
    officials = ({"AL|testville": frozenset({"emily sample"})}, {})
    for school in (True, False):
        for text in ["Emily thanked Madison.", "Mike Smith of 45 Elm Street spoke.", "Nothing here."]:
            args = ("AL", "Testville", school)
            assert served.redact_cues([text], *args, officials=officials) == [served.redact_text(text, *args, officials=officials)]
    assert served.redact_cues([], "AL", "Testville") == []
