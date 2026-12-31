"""#5938: Leader frame analysis endpoints, Boydstun everyday-frame parity, neutrality, PII redaction,
and content-safety filtering.
"""

from __future__ import annotations

import asyncio
import csv
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI

from api.policy_frames import EVERYDAY_FRAME_LABELS, everyday_frame
from api.routes import policy_questions


class _FakeConn:
    def __init__(self, handler):
        self._handler = handler

    async def fetchrow(self, sql: str, *params: Any):
        return self._handler("fetchrow", sql, params)

    async def fetch(self, sql: str, *params: Any):
        return self._handler("fetch", sql, params)


class _FakeAcquire:
    def __init__(self, conn: _FakeConn):
        self._conn = conn

    async def __aenter__(self):
        return self._conn

    async def __aexit__(self, *args):
        return False


class _FakePool:
    def __init__(self, handler):
        self._conn = _FakeConn(handler)

    def acquire(self):
        return _FakeAcquire(self._conn)


def _get(path: str, handler, monkeypatch) -> httpx.Response:
    async def fake_pool():
        return _FakePool(handler)

    async def fake_redact(payload, fields):
        return payload

    monkeypatch.setattr(policy_questions, "get_db_pool", fake_pool)
    monkeypatch.setattr(policy_questions, "redact_response", fake_redact)

    app = FastAPI()
    app.include_router(policy_questions.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
            return await client.get(path)

    return asyncio.run(go())


def test_everyday_frame_labels_match_policy_frame_seed():
    seed = Path(__file__).resolve().parents[1] / "dbt_project" / "seeds" / "policy_frame.csv"
    with seed.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    expected = {r["frame_id"]: r["everyday_label"] for r in rows}
    assert EVERYDAY_FRAME_LABELS == expected
    assert everyday_frame("economic") == "Money and taxes"
    assert everyday_frame("unknown_frame", "Fallback") == "Fallback"


def test_question_frame_profile_returns_pro_con_frames_and_empty_state(monkeypatch):
    def handler(op, sql, params):
        if op == "fetchrow" and "FROM public.policy_question" in sql:
            return {"question_id": "q1", "canonical_text": "Should towns cap short-term rentals?"}
        if op == "fetchrow" and "total_arguments" in sql:
            return {"total_arguments": 3, "total_places": 5}
        if op == "fetch" and "GROUP BY 1, 2" in sql:
            return [
                {
                    "frame_id": "economic",
                    "frame_label": "Economic",
                    "pro_arguments": 2,
                    "con_arguments": 1,
                    "pro_members": 10,
                    "con_members": 4,
                    "places_count": 5,
                }
            ]
        return []

    res = _get("/api/policy-question/q1/frame-profile", handler, monkeypatch)
    assert res.status_code == 200
    body = res.json()
    assert body["total_arguments"] == 3
    assert body["total_places"] == 5
    assert "takes no position" in body["neutral_note"]
    assert body["frames"] == [
        {
            "frame_id": "economic",
            "frame_label": "Economic",
            "everyday_frame": "Money and taxes",
            "pro_arguments": 2,
            "con_arguments": 1,
            "pro_members": 10,
            "con_members": 4,
            "places_count": 5,
        }
    ]

    def empty_handler(op, sql, params):
        if op == "fetchrow" and "FROM public.policy_question" in sql:
            return {"question_id": "q2", "canonical_text": "Unmapped question"}
        if op == "fetchrow":
            return {"total_arguments": 0, "total_places": 0}
        return []

    empty_res = _get("/api/policy-question/q2/frame-profile", empty_handler, monkeypatch)
    assert empty_res.status_code == 200
    assert empty_res.json()["frames"] == []


def test_argument_leaders_resolves_officials_filters_unsafe_and_returns_similar(monkeypatch):
    def handler(op, sql, params):
        if op == "fetchrow" and "FROM public.canonical_argument" in sql:
            return {
                "argument_id": "a1",
                "question_id": "q1",
                "stance": "con",
                "label": "Raises operating costs",
                "summary": "High maintenance fees.",
                "frame_id": "economic",
                "frame_label": "Economic",
            }
        if op == "fetch" and "FROM public.instance_argument ia" in sql:
            return [
                {
                    "source_id": "d1",
                    "state_code": "AL",
                    "jurisdiction_name": "Tuscaloosa",
                    "city": "Tuscaloosa",
                    "outcome_family": "denied",
                    "occurred_at": "2026-04-01",
                    "verbatim_excerpt": "The upkeep costs are unsustainable for the city budget.",
                    "speaker_ids": '["kip_tyner_council_member_tuscaloosa_al", "jane_doe_resident_tuscaloosa_al"]',
                    "headline": "Pool renovation funding",
                    "competing_views": "{}",
                },
                {
                    "source_id": "d2",
                    "state_code": "AL",
                    "jurisdiction_name": "Tuscaloosa",
                    "city": "Tuscaloosa",
                    "outcome_family": "denied",
                    "occurred_at": "2026-04-02",
                    "verbatim_excerpt": "This proposal is total bullshit and free crypto scam.",
                    "speaker_ids": '["kip_tyner_council_member_tuscaloosa_al"]',
                    "headline": "Unsafe excerpt test",
                    "competing_views": "{}",
                },
            ]
        if op == "fetch" and "FROM public.person_government" in sql:
            return [
                {
                    "person_id": "off-kip",
                    "full_name": "Kip Tyner",
                    "title": "Council Member",
                    "state_code": "AL",
                    "jurisdiction": "Tuscaloosa city",
                }
            ]
        if op == "fetch" and "ca.frame_id = $1" in sql:
            return [
                {
                    "question_id": "q9",
                    "question_text": "Should cities subsidize parking garages?",
                    "argument_id": "a9",
                    "stance": "con",
                    "label": "Strains capital budget",
                    "frame_id": "economic",
                    "frame_label": "Economic",
                    "member_count": 7,
                }
            ]
        return []

    res = _get("/api/policy-question/q1/arguments/a1/leaders", handler, monkeypatch)
    assert res.status_code == 200
    body = res.json()
    assert body["everyday_frame"] == "Money and taxes"
    # Only the safe decision with the confirmed sitting official is returned; resident slug & unsafe excerpt are dropped.
    assert len(body["leaders"]) == 1
    leader = body["leaders"][0]
    assert leader["person_id"] == "off-kip"
    assert leader["name"] == "Kip Tyner"
    assert leader["heard"] is False
    assert "bullshit" not in (leader["verbatim_excerpt"] or "")
    assert body["similar_arguments"][0]["argument_id"] == "a9"
    assert body["similar_arguments"][0]["everyday_frame"] == "Money and taxes"


def test_leader_frame_profile_returns_cross_jurisdiction_peers_and_empty_state(monkeypatch):
    def handler(op, sql, params):
        if op == "fetchrow" and "FROM public.person_government" in sql:
            return {
                "person_id": "off-kip",
                "full_name": "Kip Tyner",
                "title": "Council Member",
                "jurisdiction": "Tuscaloosa Government",
                "state_code": "AL",
            }
        if op == "fetch" and "FROM public.person_government" in sql:
            if "AL" in params[0]:
                return [
                    {
                        "person_id": "off-kip",
                        "full_name": "Kip Tyner",
                        "title": "Council Member",
                        "state_code": "AL",
                        "jurisdiction": "Tuscaloosa city",
                    }
                ]
            return [
                {
                    "person_id": "off-ann",
                    "full_name": "Ann Cole",
                    "title": "Mayor",
                    "state_code": "OH",
                    "jurisdiction": "Springfield city",
                }
            ]
        if op == "fetch" and "FROM public.question_instance qi" in sql:
            return [
                {
                    "question_id": "q1",
                    "question_text": "Should cities fund new pools?",
                    "source_id": "d1",
                    "state_code": "AL",
                    "jurisdiction_name": "Tuscaloosa",
                    "city": "Tuscaloosa",
                    "outcome_family": "denied",
                    "occurred_at": "2026-04-01",
                    "argument_id": "a1",
                    "verbatim_excerpt": "Operating cost exceeds projected revenue.",
                    "stance": "con",
                    "label": "High operating cost",
                    "frame_id": "economic",
                    "frame_label": "Economic",
                    "speaker_ids": '["kip_tyner_council_member_tuscaloosa_al"]',
                    "headline": "Aquatic center",
                    "competing_views": "{}",
                }
            ]
        if op == "fetch" and "ia.argument_id = ANY" in sql:
            return [
                {
                    "question_id": "q1",
                    "source_id": "d9",
                    "state_code": "OH",
                    "jurisdiction_name": "Springfield",
                    "city": "Springfield",
                    "argument_id": "a1",
                    "verbatim_excerpt": "Yearly upkeep would strain our general fund.",
                    "argument_label": "High operating cost",
                    "stance": "con",
                    "frame_id": "economic",
                    "frame_label": "Economic",
                    "speaker_ids": '["ann_cole_mayor_springfield_oh"]',
                    "competing_views": "{}",
                }
            ]
        return []

    res = _get("/api/policy-question/leaders/off-kip/frame-profile", handler, monkeypatch)
    assert res.status_code == 200
    body = res.json()
    assert body["frame_totals"] == [
        {
            "frame_id": "economic",
            "frame_label": "Economic",
            "everyday_frame": "Money and taxes",
            "pro_count": 0,
            "con_count": 1,
        }
    ]
    assert len(body["arguments"]) == 1
    assert len(body["similar_leaders"]) == 1
    assert body["similar_leaders"][0]["person_id"] == "off-ann"
    assert body["similar_leaders"][0]["state_code"] == "OH"

    def empty_handler(op, sql, params):
        if op == "fetchrow" and "FROM public.person_government" in sql:
            return {
                "person_id": "off-new",
                "full_name": "Pat Sample",
                "title": "Council Member",
                "jurisdiction": "Nowhere city",
                "state_code": "AL",
            }
        return []

    empty_res = _get("/api/policy-question/leaders/off-new/frame-profile", empty_handler, monkeypatch)
    assert empty_res.status_code == 200
    assert empty_res.json()["frame_totals"] == []
    assert empty_res.json()["arguments"] == []
    assert empty_res.json()["similar_leaders"] == []
