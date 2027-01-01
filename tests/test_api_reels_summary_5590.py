"""The topic and the decision's sentence on every clip (#5590). The DB layer is mocked: the rows are test stand-ins, and
every name and street in them is made up."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api import privacy_redaction, reel_search
from api.routes import decisions, reel_map, reels
from tests.test_api_reel_map_5525 import _Conn as _MapConn
from tests.test_api_reel_map_5525 import _get as _map
from tests.test_api_reel_map_5525 import _row as _map_row
from tests.test_api_reels_5432 import _Conn, _get, _no_officials_load, _row  # noqa: F401  (an autouse fixture)

SENTENCES = {
    "plain": "The council approved the sidewalk repairs.",
    "a resident": "The council granted Johnathan Pemberton a variance for a fence.",
    "a home": "The permit for the house at 4127 Elmwood Road was deferred for two weeks.",
    "a home the headline names": "The deck permit was deferred; the applicant said she lives at 4127 Elmwood Road.",
}


@pytest.fixture(autouse=True)
def _nothing_filtered_yet(monkeypatch):
    monkeypatch.setattr(reel_search, "_served", {"officials": None, "clips": {}})


class _DecisionConn:
    """One decision, with nothing else on record about it."""

    def __init__(self, row: dict[str, Any]) -> None:
        self.row = row

    async def fetchrow(self, sql: str, *_: Any) -> dict[str, Any] | None:
        return self.row if "FROM event_decision d" in sql else None

    async def fetch(self, *_: Any) -> list[Any]:
        return []

    async def fetchval(self, *_: Any) -> bool:
        return False

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    def acquire(self):
        return self


def _decision_page(monkeypatch: pytest.MonkeyPatch, clip: dict[str, Any]) -> dict[str, Any]:
    """What ``GET /api/decision/{id}`` answers for the decision of this clip."""
    keys = ("event_decision_id", "headline", "decision_statement", "outcome", "primary_theme", "jurisdiction_name", "state", "state_code")
    row = {f: None for f in decisions.DecisionDetail.model_fields if f not in ("documents", "meeting_record")}
    row |= {k: clip[k] for k in keys} | {"meeting_name": clip["body_name"], "analysis_id": None}

    async def pool() -> _DecisionConn:
        return _DecisionConn(row)

    async def no_place(*_: Any, **__: Any) -> tuple[None, None, None]:
        return None, None, None

    async def no_type(_: Any) -> bool:
        return False

    monkeypatch.setattr(decisions, "get_db_pool", pool)
    monkeypatch.setattr(decisions, "record_place", no_place)
    monkeypatch.setattr(decisions, "meeting_type_available", no_type)
    app = FastAPI()
    app.include_router(decisions.router, prefix="/api")

    async def go() -> httpx.Response:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(f"/api/decision/{clip['event_decision_id']}")

    r = asyncio.run(go())
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("said", SENTENCES.values(), ids=list(SENTENCES))
def test_the_sentence_is_the_one_on_the_decisions_own_page(monkeypatch, said) -> None:
    """Word for word, on the list, in a search and in the meeting: a name shortened and an address taken out the same way."""
    over = {"headline": "Permit at 4127 Elmwood considered", "decision_statement": said, "primary_theme": "Zoning and Land Use"}
    page = _decision_page(monkeypatch, _row(**over))
    assert page["decision_statement"] and page["primary_theme"] == "Zoning and Land Use"
    in_list = _get(monkeypatch, _Conn([_row(**over)], total=1)).json()["items"][0]
    in_search = _get(monkeypatch, _Conn([_row(**over)], total=1), q="permit").json()["items"][0]
    in_meeting = _map(monkeypatch, _MapConn(meeting=[_map_row(**over)]), "meetings/7").json()["moments"][0]
    for clip in (in_list, in_search, in_meeting):
        assert clip["summary"] == page["decision_statement"]
        assert clip["headline"] == page["headline"]
        assert clip["theme"] == page["primary_theme"]
        assert "decision_statement" not in clip
        assert "Pemberton" not in str(clip)
    if "4127" in said:
        assert "4127" not in str(in_list)


def test_a_sentence_with_unsafe_words_is_left_empty_and_the_clip_stays(monkeypatch) -> None:
    said = "The council approved a license for a strip club."
    body = _get(monkeypatch, _Conn([_row("a", headline="License approved", decision_statement=said), _row("b")], total=2)).json()
    assert [(i["event_decision_id"], i["headline"], i["summary"]) for i in body["items"]] == [
        ("a", "License approved", None),
        ("b", "Council approves sidewalk repairs", None),
    ]
    assert body["total"] == 2 and "strip club" not in str(body)
    moments = _map(monkeypatch, _MapConn(meeting=[_map_row(headline="License approved", decision_statement=said)]), "meetings/7")
    assert len(moments.json()["moments"]) == 1 and "strip club" not in moments.text


def test_a_search_cleans_no_sentence_beyond_its_page_twice(monkeypatch) -> None:
    """The filter takes about a millisecond a text, and a common word finds most of the clips."""
    seen: list[str] = []
    real = privacy_redaction.redact_text

    def counted(text, *args, **kwargs):
        seen.append(text)
        return real(text, *args, **kwargs)

    monkeypatch.setattr(privacy_redaction, "redact_text", counted)
    rows = [_row(f"d{i}", headline=f"Item {i} approved", decision_statement=f"Sentence {i} on record.") for i in range(6)]
    body = _get(monkeypatch, _Conn(rows, total=6), q="approved", limit=2).json()
    assert [i["summary"] for i in body["items"]] == ["Sentence 0 on record.", "Sentence 1 on record."]
    assert seen.count("Sentence 5 on record.") == 1


def test_the_topic_and_the_sentence_come_from_the_latest_reading() -> None:
    # One reading gives both, the latest one, and a clip without a decision keeps its row (a left join).
    assert " ".join(reels._DECISION_LATERAL.split()) == (
        "LEFT JOIN LATERAL ( SELECT e.decision_statement, e.primary_theme FROM event_decision e"
        " WHERE c.event_decision_id IS NOT NULL AND e.event_decision_id = c.event_decision_id"
        " ORDER BY e.extracted_at DESC LIMIT 1 ) ed ON true"
    )
    assert "ed.decision_statement AS decision_statement, ed.primary_theme AS primary_theme" in reels._COLUMNS
    for sql in (reel_map._MEETING_SQL, reels._queries(None, None)[1]):
        assert reels._COLUMNS in sql and reels._DECISION_LATERAL in sql
