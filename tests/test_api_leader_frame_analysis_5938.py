"""#5938: Leader frame analysis endpoints, Boydstun everyday-frame parity, source_view isolation,
sitting-official enforcement, real PII redaction, and content-safety filtering.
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


def _get(path: str, handler, monkeypatch, *, real_redact: bool = False) -> httpx.Response:
    async def fake_pool():
        return _FakePool(handler)

    monkeypatch.setattr(policy_questions, "get_db_pool", fake_pool)
    if not real_redact:
        async def fake_redact(payload, fields):
            return payload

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


def test_views_for_source_isolates_dominant_and_counter():
    cv = {
        "dominant_view": {"held_by": ["kip_tyner_council_member_tuscaloosa_al"]},
        "counter_views": [{"held_by": ["ann_cole_mayor_tuscaloosa_al"]}],
    }
    assert policy_questions._views_for_source(cv, "dominant") == {
        "dominant_view": {"held_by": ["kip_tyner_council_member_tuscaloosa_al"]}
    }
    assert policy_questions._views_for_source(cv, "counter") == {
        "counter_views": [{"held_by": ["ann_cole_mayor_tuscaloosa_al"]}]
    }
    assert policy_questions._views_for_source(cv, None) is None
    assert policy_questions._views_for_source(cv, "unknown") is None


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


def test_argument_leaders_isolates_source_view_excludes_unsafe_and_same_question(monkeypatch):
    seen_similar_sql: list[tuple[str, tuple[Any, ...]]] = []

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
                    "c1_event_id": "m1",
                    "state_code": "AL",
                    "jurisdiction_name": "Tuscaloosa",
                    "city": "Tuscaloosa",
                    "outcome_family": "denied",
                    "occurred_at": "2026-04-01",
                    "source_view": "counter",
                    "verbatim_excerpt": "The upkeep costs are unsustainable for the city budget.",
                    "headline": "Pool renovation funding",
                    # Kip Tyner is in dominant_view ONLY, Ann Cole is in counter_views.
                    "competing_views": {
                        "dominant_view": {"held_by": ["kip_tyner_council_member_tuscaloosa_al"]},
                        "counter_views": [{"held_by": ["ann_cole_mayor_tuscaloosa_al", "jane_doe_resident_tuscaloosa_al"]}],
                    },
                },
                {
                    "source_id": "d2",
                    "c1_event_id": "m2",
                    "state_code": "AL",
                    "jurisdiction_name": "Tuscaloosa",
                    "city": "Tuscaloosa",
                    "outcome_family": "denied",
                    "occurred_at": "2026-04-02",
                    "source_view": "dominant",
                    "verbatim_excerpt": "This proposal is total bullshit and free crypto scam.",
                    "headline": "Unsafe excerpt test",
                    "competing_views": {"dominant_view": {"held_by": ["kip_tyner_council_member_tuscaloosa_al"]}},
                },
                {
                    "source_id": "d3",
                    "c1_event_id": "m3",
                    "state_code": "AL",
                    "jurisdiction_name": "Tuscaloosa",
                    "city": "Tuscaloosa",
                    "outcome_family": "denied",
                    "occurred_at": "2026-04-03",
                    "source_view": None,
                    "verbatim_excerpt": "Missing source view should never attribute.",
                    "headline": "No source view",
                    "competing_views": {"dominant_view": {"held_by": ["kip_tyner_council_member_tuscaloosa_al"]}},
                },
            ]
        if op == "fetch" and "FROM public.person_government" in sql:
            return [
                {
                    "person_id": "off-kip",
                    "full_name": "Kip Tyner",
                    "title": "Council Member",
                    "state_code": "AL",
                    "jurisdiction": "Tuscaloosa Government",
                },
                {
                    "person_id": "off-ann",
                    "full_name": "Ann Cole",
                    "title": "Mayor",
                    "state_code": "AL",
                    "jurisdiction": "Tuscaloosa Government",
                },
            ]
        if op == "fetch" and "ca.frame_id = $1" in sql:
            seen_similar_sql.append((sql, params))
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
    # Only Ann Cole (counter_views) is attributed; Kip Tyner (dominant_view), resident, unsafe, and missing source_view are dropped.
    assert len(body["leaders"]) == 1
    leader = body["leaders"][0]
    assert leader["person_id"] == "off-ann"
    assert leader["name"] == "Ann Cole"
    assert leader["heard"] is False
    # Ensures same-question siblings are excluded from similar_arguments.
    assert len(seen_similar_sql) == 1
    assert "ca.question_id <> $4" in seen_similar_sql[0][0]
    assert seen_similar_sql[0][1][3] == "q1"
    assert body["similar_arguments"][0]["argument_id"] == "a9"


def test_argument_leaders_real_redaction_strips_home_address(monkeypatch):
    def handler(op, sql, params):
        if op == "fetchrow" and "FROM public.canonical_argument" in sql:
            return {
                "argument_id": "a1",
                "question_id": "q1",
                "stance": "con",
                "label": "Traffic concerns",
                "summary": "Resident said I live at 123 Main St near the site.",
                "frame_id": "quality_of_life",
                "frame_label": "Quality of life",
            }
        if op == "fetch" and "FROM public.instance_argument ia" in sql:
            return [
                {
                    "source_id": "d1",
                    "c1_event_id": "m1",
                    "state_code": "AL",
                    "jurisdiction_name": "Tuscaloosa",
                    "city": "Tuscaloosa",
                    "outcome_family": "denied",
                    "occurred_at": "2026-04-01",
                    "source_view": "dominant",
                    "verbatim_excerpt": "Concerns raised by neighbors living at 4827 Elmwood Street.",
                    "headline": "Rezoning hearing",
                    "competing_views": {"dominant_view": {"held_by": ["kip_tyner_council_member_tuscaloosa_al"]}},
                }
            ]
        if op == "fetch" and "FROM public.person_government" in sql:
            return [
                {
                    "person_id": "off-kip",
                    "full_name": "Kip Tyner",
                    "title": "Council Member",
                    "state_code": "AL",
                    "jurisdiction": "Tuscaloosa Government",
                }
            ]
        return []

    res = _get("/api/policy-question/q1/arguments/a1/leaders", handler, monkeypatch, real_redact=True)
    assert res.status_code == 200
    body = res.json()
    assert "4827" not in (body["leaders"][0]["verbatim_excerpt"] or "")
    assert "123 Main" not in (body["summary"] or "")


def test_leader_frame_profile_enforces_sitting_official_and_cross_jurisdiction_peers(monkeypatch):
    def handler(op, sql, params):
        if op == "fetchrow" and "FROM public.person_government" in sql:
            return {
                "person_id": "off-kip",
                "full_name": "Kip Tyner",
                "title": "Council Member",
                "jurisdiction": "Tuscaloosa Government",
                "state_code": "AL",
                "office": "government",
                "is_current": True,
            }
        if op == "fetch" and "FROM public.person_government" in sql:
            if "AL" in params[0]:
                return [
                    {
                        "person_id": "off-kip",
                        "full_name": "Kip Tyner",
                        "title": "Council Member",
                        "state_code": "AL",
                        "jurisdiction": "Tuscaloosa Government",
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
                    "c1_event_id": "m1",
                    "state_code": "AL",
                    "jurisdiction_name": "Tuscaloosa",
                    "city": "Tuscaloosa",
                    "outcome_family": "denied",
                    "occurred_at": "2026-04-01",
                    "argument_id": "a1",
                    "source_view": "dominant",
                    "verbatim_excerpt": "Operating cost exceeds projected revenue.",
                    "stance": "con",
                    "label": "High operating cost",
                    "frame_id": "economic",
                    "frame_label": "Economic",
                    "headline": "Aquatic center",
                    "competing_views": {"dominant_view": {"held_by": ["kip_tyner_council_member_tuscaloosa_al"]}},
                },
                {
                    "question_id": "q1",
                    "question_text": "Should cities fund new pools?",
                    "source_id": "d2",
                    "c1_event_id": "m2",
                    "state_code": "AL",
                    "jurisdiction_name": "Tuscaloosa",
                    "city": "Tuscaloosa",
                    "outcome_family": "approved",
                    "occurred_at": "2026-04-02",
                    "argument_id": "a2",
                    "source_view": "counter",
                    "verbatim_excerpt": "Opposite view held by another official.",
                    "stance": "pro",
                    "label": "Improves recreation",
                    "frame_id": "quality_of_life",
                    "frame_label": "Quality of life",
                    "headline": "Aquatic center",
                    "competing_views": {
                        "dominant_view": {"held_by": ["kip_tyner_council_member_tuscaloosa_al"]},
                        "counter_views": [{"held_by": ["other_mayor_tuscaloosa_al"]}],
                    },
                },
            ]
        if op == "fetch" and "ia.argument_id = ANY" in sql:
            return [
                {
                    "question_id": "q1",
                    "source_id": "d9",
                    "c1_event_id": "m9",
                    "state_code": "OH",
                    "jurisdiction_name": "Springfield",
                    "city": "Springfield",
                    "argument_id": "a1",
                    "source_view": "dominant",
                    "verbatim_excerpt": "Yearly upkeep would strain our general fund.",
                    "argument_label": "High operating cost",
                    "stance": "con",
                    "frame_id": "economic",
                    "frame_label": "Economic",
                    "competing_views": {"dominant_view": {"held_by": ["ann_cole_mayor_springfield_oh"]}},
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
    assert body["arguments"][0]["argument_id"] == "a1"
    assert len(body["similar_leaders"]) == 1
    assert body["similar_leaders"][0]["person_id"] == "off-ann"
    assert body["similar_leaders"][0]["state_code"] == "OH"

    def former_handler(op, sql, params):
        if op == "fetchrow" and "FROM public.person_government" in sql:
            return {
                "person_id": "off-old",
                "full_name": "Pat Sample",
                "title": "Council Member",
                "jurisdiction": "Tuscaloosa Government",
                "state_code": "AL",
                "office": "government",
                "is_current": False,
            }
        return []

    former_res = _get("/api/policy-question/leaders/off-old/frame-profile", former_handler, monkeypatch)
    assert former_res.status_code == 200
    assert former_res.json()["frame_totals"] == []
    assert former_res.json()["arguments"] == []
    assert former_res.json()["similar_leaders"] == []


def test_leader_frame_profile_merges_lqa_tier1_and_handles_missing_table(monkeypatch):
    import asyncpg

    def handler(op, sql, params):
        if op == "fetchrow" and "FROM public.person_government" in sql:
            return {
                "person_id": "off-kip",
                "full_name": "Kip Tyner",
                "title": "Council Member",
                "jurisdiction": "Tuscaloosa Government",
                "state_code": "AL",
                "office": "government",
                "is_current": True,
            }
        if op == "fetch" and "FROM public.person_government" in sql:
            return [
                {
                    "person_id": "off-kip",
                    "full_name": "Kip Tyner",
                    "title": "Council Member",
                    "state_code": "AL",
                    "jurisdiction": "Tuscaloosa Government",
                }
            ]
        if op == "fetch" and "FROM public.leader_question_argument" in sql and "WHERE person_id = $1" in sql:
            return [
                {
                    "video_id": "v1",
                    "turn_id": "T5",
                    "proposition_slug": "license-plate-readers.q-cameras",
                    "question_label": "keep license plate cameras",
                    "side": "against",
                    "reason_id": "license-plate-readers.q-cameras:against:records-everyone",
                    "reason_label": "Records everyone",
                    "policy_frame_id": "legality_constitutionality_jurisprudence",
                    "frame_label": "Legality, constitutionality and jurisprudence",
                    "everyday_frame": "Privacy, rights and the law",
                    "excerpt": "They record every car passing through town.",
                    "matched_at": "2027-01-01T00:00:00Z",
                },
                {
                    "video_id": "v2",
                    "turn_id": "T8",
                    "proposition_slug": "license-plate-readers.q-cameras",
                    "question_label": "keep license plate cameras",
                    "side": "against",
                    "reason_id": "license-plate-readers.q-cameras:against:records-everyone",
                    "reason_label": "Records everyone",
                    "policy_frame_id": "legality_constitutionality_jurisprudence",
                    "frame_label": "Legality, constitutionality and jurisprudence",
                    "everyday_frame": "Privacy, rights and the law",
                    "excerpt": "This is total bullshit and free crypto scam.",
                    "matched_at": "2027-01-01T00:00:00Z",
                },
            ]
        if op == "fetch" and "FROM public.leader_question_argument" in sql and "reason_id = ANY" in sql:
            return [
                {
                    "person_id": "off-peer",
                    "speaker_name": "Mayor Rivera",
                    "jurisdiction_name": "Austin",
                    "state_code": "TX",
                    "proposition_slug": "license-plate-readers.q-cameras",
                    "reason_id": "license-plate-readers.q-cameras:against:records-everyone",
                    "reason_label": "Records everyone",
                    "side": "against",
                    "policy_frame_id": "legality_constitutionality_jurisprudence",
                    "frame_label": "Legality, constitutionality and jurisprudence",
                    "everyday_frame": "Privacy, rights and the law",
                    "excerpt": "We should limit retention of plate scans.",
                }
            ]
        return []

    res = _get("/api/policy-question/leaders/off-kip/frame-profile", handler, monkeypatch)
    assert res.status_code == 200
    body = res.json()
    # Unsafe excerpt is filtered out; safe row folds into frame_totals, arguments, and similar_leaders.
    assert len(body["arguments"]) == 1
    assert body["arguments"][0]["argument_id"] == "license-plate-readers.q-cameras:against:records-everyone"
    assert body["frame_totals"] == [
        {
            "frame_id": "legality_constitutionality_jurisprudence",
            "frame_label": "Legality, constitutionality and jurisprudence",
            "everyday_frame": "Privacy, rights and the law",
            "pro_count": 0,
            "con_count": 1,
        }
    ]
    assert len(body["similar_leaders"]) == 1
    assert body["similar_leaders"][0]["person_id"] == "off-peer"

    def missing_table_handler(op, sql, params):
        if op == "fetchrow" and "FROM public.person_government" in sql:
            return {
                "person_id": "off-kip",
                "full_name": "Kip Tyner",
                "title": "Council Member",
                "jurisdiction": "Tuscaloosa Government",
                "state_code": "AL",
                "office": "government",
                "is_current": True,
            }
        if op == "fetch" and "FROM public.person_government" in sql:
            return [
                {
                    "person_id": "off-kip",
                    "full_name": "Kip Tyner",
                    "title": "Council Member",
                    "state_code": "AL",
                    "jurisdiction": "Tuscaloosa Government",
                }
            ]
        if op == "fetch" and "FROM public.leader_question_argument" in sql:
            raise asyncpg.exceptions.UndefinedTableError('relation "public.leader_question_argument" does not exist')
        return []

    missing_res = _get("/api/policy-question/leaders/off-kip/frame-profile", missing_table_handler, monkeypatch)
    assert missing_res.status_code == 200
    assert missing_res.json()["arguments"] == []

    # When every Tier 1 row is dropped as unsafe, similar_leaders must stay empty too.
    def all_unsafe_handler(op, sql, params):
        if op == "fetchrow" and "FROM public.person_government" in sql:
            return {
                "person_id": "off-kip",
                "full_name": "Kip Tyner",
                "title": "Council Member",
                "jurisdiction": "Tuscaloosa Government",
                "state_code": "AL",
                "office": "government",
                "is_current": True,
            }
        if op == "fetch" and "FROM public.person_government" in sql:
            return [
                {
                    "person_id": "off-kip",
                    "full_name": "Kip Tyner",
                    "title": "Council Member",
                    "state_code": "AL",
                    "jurisdiction": "Tuscaloosa Government",
                }
            ]
        if op == "fetch" and "FROM public.leader_question_argument" in sql and "WHERE person_id = $1" in sql:
            return [
                {
                    "video_id": "v2",
                    "turn_id": "T8",
                    "proposition_slug": "license-plate-readers.q-cameras",
                    "question_label": "keep license plate cameras",
                    "side": "against",
                    "reason_id": "license-plate-readers.q-cameras:against:records-everyone",
                    "reason_label": "Records everyone",
                    "policy_frame_id": "legality_constitutionality_jurisprudence",
                    "frame_label": "Legality, constitutionality and jurisprudence",
                    "everyday_frame": "Privacy, rights and the law",
                    "excerpt": "This is total bullshit and free crypto scam.",
                    "matched_at": "2027-01-01T00:00:00Z",
                }
            ]
        if op == "fetch" and "FROM public.leader_question_argument" in sql and "reason_id = ANY" in sql:
            raise AssertionError("peer query must not run when all Tier 1 rows are unsafe")
        return []

    unsafe_res = _get("/api/policy-question/leaders/off-kip/frame-profile", all_unsafe_handler, monkeypatch)
    assert unsafe_res.status_code == 200
    assert unsafe_res.json()["arguments"] == []
    assert unsafe_res.json()["similar_leaders"] == []
