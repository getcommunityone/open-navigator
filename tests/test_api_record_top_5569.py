"""What the top of a decision's and a meeting's page reads (#5569): the meeting's page, the town, the clip and the votes."""
from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

import api.record_place as rp
from api.routes import decisions as d
from api.routes import meetings as m

DECISION = {
    "event_decision_id": "d-7", "headline": "Adopt the budget", "decision_statement": "The council adopted the budget.",
    "outcome": "Approved", "primary_theme": "Budget", "vote_tally": '{"yes": 4, "no": 1}', "human_element": None,
    "competing_views": None, "smart_brevity": None, "legislation_refs": None, "financial_item_refs": None,
    "place_refs": None, "jurisdiction_name": "Example City", "jurisdiction_type": "city", "state": "Alabama",
    "state_code": "AL", "city": "Example City", "c1_event_id": "c1-7", "analysis_id": 42, "decision_id": None,
    "subject_id": None, "source_ai_model": None, "extracted_at": datetime(2026, 1, 1, 8, 0),
    "meeting_name": "City Council", "meeting_date": "2026-11-10", "meeting_video_id": None, "meeting_type": None,
}
MEETING = {
    "event_meeting_id": 42, "c1_event_id": "c1-7", "body_name": "City Council", "jurisdiction_name": "Example City",
    "jurisdiction_type": "city", "state": "Alabama", "state_code": "AL", "city": "Example City",
    "meeting_date": "2026-11-10", "video_id": None, "meeting_type": None,
}
LISTED = [
    {"event_decision_id": "d-7", "headline": "Adopt the budget", "decision_statement": None, "outcome": "Approved",
     "primary_theme": "Budget", "vote_yes": 4, "vote_no": 1},
    {"event_decision_id": "d-8", "headline": "Fence request", "decision_statement": None, "outcome": "Denied",
     "primary_theme": None, "vote_yes": None, "vote_no": None},
]


class _Conn:
    def __init__(self, *, linked: str | None = "example_01", clip: float | None = 75.0, clip_error: bool = False,
                 record: dict | None = None):
        self.linked, self.clip, self.clip_error, self.record = linked, clip, clip_error, record or {}

    async def fetchrow(self, sql: str, *params: Any):
        if "FROM event_decision" in sql:
            return {**DECISION, **self.record}
        body = {"body_name": self.record["meeting_name"]} if "meeting_name" in self.record else {}
        return {**MEETING, **self.record, **body} if "event_meeting" in sql else None

    async def fetch(self, sql: str, *params: Any):
        if "event_meeting_jurisdiction" in sql:
            return [{"jurisdiction_id": self.linked, "state_code": "AL"}] if self.linked else []
        if "FROM decision_clip" in sql:
            if self.clip_error:
                raise RuntimeError("relation decision_clip does not exist")
            return [] if self.clip is None else [{"window_start_seconds": self.clip}]
        return LISTED if "FROM event_decision" in sql else []


class _Acq:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *exc):
        return False


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return _Acq(self.conn)


@pytest.fixture
def get(monkeypatch):
    """Asks one route on a stub warehouse. ``vouched`` is what the meeting cards' own check makes of the town."""

    def ask(path: str, conn: _Conn, vouched: str | None = "Example City") -> dict:
        async def pool():
            return _Pool(conn)

        async def no_type(_conn):
            return False

        async def vouch(_conn, cards):
            for c in cards:
                c.jurisdiction_place_name = vouched
                if vouched is None:
                    c.jurisdiction_id = None

        for mod in (d, m):
            monkeypatch.setattr(mod, "get_db_pool", pool)
            monkeypatch.setattr(mod, "meeting_type_available", no_type)
        monkeypatch.setattr(rp, "_vouch_places", vouch)
        app = FastAPI()
        app.include_router(d.router, prefix="/api")
        app.include_router(m.router, prefix="/api")

        async def go():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.get(path)

        r = asyncio.run(go())
        assert r.status_code == 200, r.text
        return r.json()

    return ask


def test_a_decision_names_its_meeting_its_town_and_its_clip(get):
    body = get("/api/decision/d-7", _Conn())
    assert body["event_meeting_id"] == 42
    assert (body["jurisdiction_id"], body["jurisdiction_place_name"]) == ("example_01", "Example City")
    assert body["clip_start_seconds"] == 75.0
    assert "analysis_id" not in body


def test_a_town_that_fails_the_cards_check_is_left_out(get):
    for path in ("/api/decision/d-7", "/api/meeting/42"):
        body = get(path, _Conn(), vouched=None)
        assert body["jurisdiction_id"] is None
        assert body["jurisdiction_place_name"] is None
        # The page still says where it was.
        assert body["jurisdiction_name"] == "Example City"


def test_a_meeting_with_no_town_link_has_none(get):
    assert get("/api/meeting/42", _Conn(linked=None))["jurisdiction_id"] is None


NAMELESS = {"jurisdiction_name": None, "city": None, "state": None, "state_code": None}


def test_a_record_with_no_state_gives_the_towns_own(get):
    for path in ("/api/decision/d-7", "/api/meeting/42"):
        body = get(path, _Conn(record=NAMELESS))
        assert (body["jurisdiction_place_name"], body["state_code"]) == ("Example City", "AL")
        # With no town there is nothing to take a state from.
        assert get(path, _Conn(record=NAMELESS, linked=None))["state_code"] is None


def test_a_body_that_names_another_government_takes_the_town_away(get):
    for path in ("/api/decision/d-7", "/api/meeting/42"):
        body = get(path, _Conn(record={**NAMELESS, "meeting_name": "Otherville City Council"}), vouched="Example County")
        assert (body["jurisdiction_id"], body["jurisdiction_place_name"], body["state_code"]) == (None, None, None)
        # A record that names its own place was checked against that name already.
        kept = get(path, _Conn(record={"meeting_name": "Otherville City Council"}))
        assert kept["jurisdiction_id"] == "example_01"


@pytest.mark.parametrize(
    ("body", "place", "other"),
    [
        ("Otherville City Council", "Example County", True),
        ("Example County Board of Supervisors", "Example", True),
        ("Example City Council", "Example County", True),
        ("Example City Council", "Example", False),
        ("City of Example City Council", "Example", False),
        ("Example County Commission", "Example County", False),
        ("Example Town Council", "Example", False),
        ("Regular City Council Meeting", "Example", False),
        ("City Council", "Example", False),
        ("Planning Commission", "Example", False),
        (None, "Example", False),
    ],
)
def test_whose_body_it_is(body, place, other):
    assert rp._another_government(body, place) is other


def test_no_clip_or_no_clip_table_is_null(get):
    assert get("/api/decision/d-7", _Conn(clip=None))["clip_start_seconds"] is None
    assert get("/api/decision/d-7", _Conn(clip_error=True))["clip_start_seconds"] is None


def test_a_meeting_gives_each_decisions_vote_and_never_a_zero_for_a_missing_one(get):
    body = get("/api/meeting/42", _Conn())
    assert body["jurisdiction_id"] == "example_01"
    assert [(x["vote_yes"], x["vote_no"]) for x in body["decisions"]] == [(4, 1), (None, None)]
