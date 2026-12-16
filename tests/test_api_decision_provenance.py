"""GET /api/decision/{id} loads provenance through the meeting video (#3682)."""
from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

import httpx
from fastapi import FastAPI

from api.routes import decisions as d

DECISION = {
    "event_decision_id": "d-7",
    "headline": "Adopt the budget",
    "decision_statement": None,
    "outcome": "approved",
    "primary_theme": None,
    "vote_tally": None,
    "human_element": None,
    "competing_views": None,
    "smart_brevity": None,
    "legislation_refs": None,
    "financial_item_refs": None,
    "place_refs": None,
    "jurisdiction_name": "Tuscaloosa",
    "jurisdiction_type": "city",
    "state": "Alabama",
    "state_code": "AL",
    "city": "Tuscaloosa",
    "c1_event_id": "c1-7",
    # Stable meeting id (#2691), not bronze_events_analysis_ai.id.
    "analysis_id": 42,
    "decision_id": None,
    "subject_id": None,
    "source_ai_model": "fallback-model",
    "extracted_at": datetime(2026, 1, 1, 8, 0),
    "meeting_name": "City Council",
    "meeting_date": "2026-11-10",
    "meeting_video_id": "abc123",
    "meeting_type": None,
}
PROV = {
    "video_id": "abc123",
    "ai_model": "gemini-2.5-flash-lite",
    "generated_at": datetime(2026, 11, 11, 9, 30),
    "analysis_tier": "full",
    "prompt_name": "policy_analysis_part_1",
    "prompt_sha": "a1b2c3",
    "transcript_source": "youtube_captions",
    "analyses_for_meeting": 2,
}


class _Conn:
    def __init__(self, decision: dict, prov: dict | None, prov_error: bool = False):
        self.decision, self.prov, self.prov_error = decision, prov, prov_error
        self.prov_sql: str | None = None
        self.prov_params: tuple[Any, ...] | None = None

    async def fetchrow(self, sql: str, *params: Any):
        if "event_analysis_provenance" in sql:
            self.prov_sql = sql
            self.prov_params = params
            if self.prov_error:
                raise RuntimeError("relation event_analysis_provenance does not exist")
            # analysis_id is the meeting id. Only the decision's video resolves provenance.
            if params == ("abc123",):
                return self.prov
            return None
        return self.decision

    async def fetch(self, sql: str, *params: Any):
        return []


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


def _get(monkeypatch, conn: _Conn, decision_id: str = "d-7") -> httpx.Response:
    async def pool():
        return _Pool(conn)

    async def no_type(_conn):
        return False

    async def passthrough(payload, *args, **kwargs):
        return payload

    monkeypatch.setattr(d, "get_db_pool", pool)
    monkeypatch.setattr(d, "meeting_type_available", no_type)
    monkeypatch.setattr(d, "meeting_type_by_video_sql", lambda *_a, **_k: "NULL::text AS meeting_type")
    monkeypatch.setattr(d, "redact_response", passthrough)
    app = FastAPI()
    app.include_router(d.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(f"/api/decision/{decision_id}")

    return asyncio.run(go())


def test_decision_provenance_uses_the_video_not_the_meeting_id(monkeypatch) -> None:
    conn = _Conn(DECISION, PROV)
    body = _get(monkeypatch, conn).json()
    p = body["provenance"]
    assert p["model"] == "gemini-2.5-flash-lite"
    assert p["prompt_name"] == "policy_analysis_part_1" and p["prompt_version"] == "a1b2c3"
    assert p["tier"] == "full" and p["analyses_for_meeting"] == 2
    assert p["video_url"] == "https://www.youtube.com/watch?v=abc123"
    assert conn.prov_params == ("abc123",)
    assert conn.prov_sql is not None
    assert "video_id = $1" in conn.prov_sql
    assert "analysis_id = $1" not in conn.prov_sql
    assert "is_preferred DESC" in conn.prov_sql
    assert "generated_at DESC" in conn.prov_sql


def test_missing_provenance_never_fails_the_decision(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(DECISION, None, prov_error=True))
    assert r.status_code == 200
    p = r.json()["provenance"]
    # The decision's own recorded model remains. The analysis facts stay empty.
    assert p["model"] == "fallback-model"
    assert p["prompt_name"] is None and p["tier"] is None and p["analyses_for_meeting"] is None


def test_a_decision_without_a_video_does_not_query_by_analysis_id(monkeypatch) -> None:
    decision = {**DECISION, "meeting_video_id": None}
    conn = _Conn(decision, PROV)
    body = _get(monkeypatch, conn).json()
    assert conn.prov_sql is None
    assert body["provenance"]["model"] == "fallback-model"
    assert body["provenance"]["video_url"] is None
    assert body["provenance"]["prompt_name"] is None
