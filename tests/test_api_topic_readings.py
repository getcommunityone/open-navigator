"""#2016: the topic maps read the v4 proposition readings, by side, gated by the publish rule.

Pure-function tests for the label -> stance mapping and the gate, plus mocked-DB tests for the v4/v1 routing. The rows
are test stand-ins shaped like the served marts, not warehouse figures.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api import topic_readings as tr
from api.routes import topics
from api.topic_readings import TopicSide

P, C = tr.PUBLIC_AXIS, tr.COUNCIL_AXIS
P1 = "homelessness-and-shelters.p1-continue-existing"
P2 = "homelessness-and-shelters.p2-add-new-capacity"


def r(label: str, enough: bool = True) -> tuple[str, bool]:
    return (label, enough)


# --- label -> stance ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "readings,expected",
    [
        ([r("for_only")], "for"),
        ([r("against_only")], "against"),
        ([r("both_heard")], "split"),
        ([r("for_only"), r("against_only")], "split"),
        ([r("for_only"), r("did_not_speak")], "for"),
        ([r("did_not_speak")], "silent"),
        ([r("no_stance")], "silent"),
        ([r("unclear"), r("unclear")], None),
        ([r("for_only", enough=False)], None),
        ([], None),
    ],
)
def test_public_axis_mapping(readings, expected):
    assert tr.axis_stance(readings, P) == expected


@pytest.mark.parametrize(
    "readings,expected",
    [
        ([r("for_only")], "for"),
        ([r("against_only"), r("consent_vote")], "against"),
        ([r("both_heard")], "split"),
        ([r("consent_vote")], "silent"),
        ([r("procedural_only")], "silent"),
        ([r("no_stance")], "silent"),
        ([r("did_not_speak")], None),  # not an officials label
        ([r("unclear")], None),
    ],
)
def test_council_axis_mapping(readings, expected):
    assert tr.axis_stance(readings, C) == expected


@pytest.mark.parametrize(
    "pub,cou,expected",
    [
        ("for", "for", "for"),
        ("for", "against", "split"),
        ("split", "for", "split"),
        ("silent", "split", "split"),
        ("for", "silent", "for"),
        (None, "against", "against"),
        ("silent", None, "silent"),
        ("silent", "silent", "silent"),
        (None, None, None),
    ],
)
def test_all_side_combination(pub, cou, expected):
    assert tr.combine_stances(pub, cou) == expected


def test_side_stance_picks_the_axis():
    pub, cou = [r("for_only")], [r("against_only")]
    assert tr.side_stance(TopicSide.public, pub, cou) == "for"
    assert tr.side_stance(TopicSide.council, pub, cou) == "against"
    assert tr.side_stance(TopicSide.all, pub, cou) == "split"


def test_sql_is_built_from_the_same_label_sets():
    sql = tr.v4_stance_ctes(TopicSide.all, "$3")
    for label in (*tr.FOR_LABELS, *tr.AGAINST_LABELS, *tr.SILENT_LABELS[P], *tr.SILENT_LABELS[C]):
        assert f"'{label}'" in sql
    assert "r.topic_id = $1" in sql and "r.enough_evidence" in sql
    assert "r.proposition_slug = $3" in sql  # scoped to one proposition
    assert "'public_presence', 'officials'" in sql
    assert "r.axis IN ('public_presence')" in tr.v4_stance_ctes(TopicSide.public, "$3")
    assert "v4_pc" not in tr.v4_stance_ctes(TopicSide.council, "$3")


def test_side_is_an_enum_and_axes_follow_the_side():
    assert tr.SIDE_AXES[TopicSide.public] == (P,)
    assert tr.SIDE_AXES[TopicSide.council] == (C,)
    assert set(tr.SIDE_AXES[TopicSide.all]) == {P, C}


# --- one proposition at a time -----------------------------------------------------------------------------------


def test_other_propositions_never_make_a_split():
    """A for_only on p1 and an against_only on p2 are different questions (p2 may point the other way): not a split."""
    rows = [(P1, P, "for_only", True), (P2, P, "against_only", True)]
    assert tr.proposition_side_stance(TopicSide.public, rows, P1) == "for"
    assert tr.proposition_side_stance(TopicSide.public, rows, P2) == "against"
    # Within one proposition the same two readings are a split.
    same = [(P1, P, "for_only", True), (P1, P, "against_only", True)]
    assert tr.proposition_side_stance(TopicSide.public, same, P1) == "split"


def test_all_side_stays_inside_the_proposition():
    rows = [(P1, P, "for_only", True), (P2, C, "against_only", True)]
    assert tr.proposition_side_stance(TopicSide.all, rows, P1) == "for"
    assert tr.proposition_side_stance(TopicSide.all, rows, P2) == "against"
    assert tr.proposition_side_stance(TopicSide.council, rows, P1) is None


def test_gates_and_counts_filter_on_the_proposition():
    assert "p.proposition_slug = $4" in tr.PLACE_GATE_SQL
    assert "a.proposition_slug = $5" in tr.AREA_GATE_SQL
    assert "proposition_slug = $3" in tr.v4_counts_by("state_code", TopicSide.public)
    assert "r.proposition_slug = $3" in topics._places_v4_sql(TopicSide.public)


def test_proposition_order_is_numeric_and_literals_are_checked():
    slugs = ["t.p10-x", "t.p2-b", "t.p1-a"]
    assert sorted(slugs, key=tr.proposition_order) == ["t.p1-a", "t.p2-b", "t.p10-x"]
    assert tr.proposition_literal(P1) == f"'{P1}'"
    with pytest.raises(ValueError):
        tr.proposition_literal("x'; select 1 --")


class _RouteConn:
    def __init__(self, slugs):
        self.slugs = slugs

    async def fetch(self, sql, *params):
        return [{"proposition_slug": s} for s in self.slugs]


def _resolve(slugs, requested, topic_id=100018):
    return asyncio.run(tr.resolve_proposition(_RouteConn(slugs), topic_id, requested))


def test_default_is_the_lowest_pn_and_picker_lists_all():
    choice = _resolve([P2, "homelessness-and-shelters.p10-z", P1], None)
    assert choice.slug == P1
    assert [s for s, _ in choice.propositions] == [P1, P2, "homelessness-and-shelters.p10-z"]
    assert dict(choice.propositions)[P1]  # a label: the registry phrase, else the slug


def test_requested_proposition_must_belong_to_the_topic():
    assert _resolve([P1, P2], P2).slug == P2
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as e:
        _resolve([P1, P2], "bike-lanes.p1-add-lane")
    assert e.value.status_code == 422


def test_no_rows_means_v1_but_a_bad_slug_is_still_422():
    from fastapi import HTTPException

    assert _resolve([], None) is None
    assert _resolve([], P1) is None  # registry knows the topic's slug; no readings yet: v1 path
    with pytest.raises(HTTPException):
        _resolve([], "nope.p1-x")


# --- publish gate ------------------------------------------------------------------------------------------------


def test_publish_gate_reasons():
    assert tr.publish_gate({"publishable": True, "meets_floor": True}) == (True, None)
    assert tr.publish_gate({"publishable": False, "meets_floor": True}) == (False, "not_validated")
    assert tr.publish_gate({"publishable": False, "meets_floor": False}) == (False, "below_floor")
    assert tr.publish_gate(None) == (False, "no_reading")


def test_silent_counts_from_label_counts():
    assert tr.silent_from_label_counts('{"did_not_speak": 4, "no_stance": 1, "for_only": 9}', P) == 5
    assert tr.silent_from_label_counts({"consent_vote": 2, "procedural_only": 1}, C) == 3
    assert tr.silent_from_label_counts(None, P) == 0


# --- routing and shaping -----------------------------------------------------------------------------------------


def test_said_sql_routes_v1_and_v4():
    v1_items, _ = topics.said_sql(None)
    v4_items, v4_counts = topics.said_sql(TopicSide.council, P1)
    assert "topic_meeting_lean" in v1_items and "proposition_meeting_reading" not in v1_items
    assert "proposition_meeting_reading" in v4_items and "topic_meeting_lean" not in v4_items
    assert "proposition_meeting_reading" in v4_counts
    assert f"r.proposition_slug = '{P1}'" in v4_items and f"r.proposition_slug = '{P1}'" in v4_counts
    assert topics._SAID_ITEMS_SQL == v1_items


def test_places_v4_sql_overlays_v4_counts_not_the_lean_mart():
    sql = topics._places_v4_sql(TopicSide.public)
    assert "proposition_meeting_reading" in sql and "topic_place_meeting" not in sql


def _place(jid: str) -> dict[str, Any]:
    return {
        "jurisdiction_id": jid, "jurisdiction_name": jid, "jurisdiction_type": "city", "geoid": None, "latitude": 1.0,
        "longitude": 2.0, "meetings": 3, "lean_meetings": 2, "public_against_meetings": 1, "public_for_meetings": 0,
        "no_side_meetings": 0, "silent_meetings": 1, "disagreement_meetings": 0,
    }


def _area(level: str, aid: str, publishable: bool, floor: bool) -> dict[str, Any]:
    return {
        "area_level": level, "area_id": aid, "area_name": aid, "state_code": "AL", "axis": P, "meetings_read": 9,
        "meetings_enough_evidence": 6, "for_only_meetings": 1, "against_only_meetings": 2, "both_heard_meetings": 0,
        "label_counts": '{"did_not_speak": 3}', "meets_floor": floor, "validation_passed": publishable,
        "publishable": publishable,
    }


def test_shape_v4_gates_places_and_areas_and_keeps_counts():
    place_gate = [{"jurisdiction_id": "a", "publishable": True, "meets_floor": True}]
    area_gate = [_area("state", "AL", True, True), _area("county", "01073", False, True), _area("county", "01001", False, False)]
    out = topics.shape_topic_places(
        1, "AL", 6, [_place("a"), _place("b")], reading="v4", side=TopicSide.public,
        place_gate=place_gate, area_gate=area_gate,
        choice=tr.PropositionChoice(P1, ((P1, "x"), (P2, "y"))),
    )
    a, b = out.by_place
    assert (a.publishable, a.publish_reason) == (True, None)
    assert (b.publishable, b.publish_reason) == (False, "no_reading")
    assert b.speakers_against == 1  # counts stay, never zeroed by the gate
    assert out.proposition == P1 and [p.slug for p in out.propositions] == [P1, P2]
    assert out.state_area.publishable is True and out.state_area.silent_meetings == 3
    assert [(c.area_id, c.publish_reason) for c in out.by_county] == [("01073", "not_validated"), ("01001", "below_floor")]


def test_shape_v1_leaves_the_gate_fields_empty():
    out = topics.shape_topic_places(1, "AL", 3, [_place("a")])
    assert out.reading == "v1" and out.by_place[0].publishable is None and out.by_county == [] and out.state_area is None


def test_state_map_v4_gate_without_summary_publishes_nothing():
    counts = [{"state_code": "AL", "state": "Alabama", "meetings": 12}]
    v4 = [{"state_code": "AL", "read_meetings": 4, "for_meetings": 1, "against_meetings": 2, "split_meetings": 0, "silent_meetings": 1}]
    st = topics.merge_v4_stance_by_state(counts, v4, None)[0]
    assert (st.public_for_meetings, st.public_against_meetings, st.silent_meetings) == (1, 2, 1)
    assert (st.publishable, st.publish_reason, st.area_level) == (False, "no_reading", "state")


# --- endpoint: side param and v4 routing -------------------------------------------------------------------------


class _Conn:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if "SELECT DISTINCT proposition_slug" in sql:
            return [{"proposition_slug": P2}, {"proposition_slug": P1}]
        if "AS read_meetings" in sql:
            return [{"state_code": "AL", "read_meetings": 4, "for_meetings": 1, "against_meetings": 2, "split_meetings": 0, "silent_meetings": 1}]
        if "proposition_area_summary" in sql:
            return [_area("state", "AL", False, True)]
        if "topic_transcript_link" in sql:
            return [{"state_code": "AL", "state": "Alabama", "meetings": 12}]
        return []


class _Acq:
    def __init__(self, c): self.c = c
    async def __aenter__(self): return self.c
    async def __aexit__(self, *_): return None


class _Pool:
    def __init__(self, c): self.c = c
    def acquire(self): return _Acq(self.c)


def _get(monkeypatch, params: dict[str, Any]):
    conn = _Conn()

    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(topics, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(topics.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/topics/100018/state-map", params=params)

    return asyncio.run(go()), conn


def test_state_map_v4_reads_the_side_and_gates(monkeypatch):
    resp, conn = _get(monkeypatch, {"state": "al", "side": "council"})
    body = resp.json()
    assert resp.status_code == 200 and body["reading"] == "v4" and body["side"] == "council"
    al = body["by_state"][0]
    assert al["public_against_meetings"] == 2 and al["publishable"] is False and al["publish_reason"] == "not_validated"
    count_sql, count_params = next(c for c in conn.calls if "AS read_meetings" in c[0])
    assert "r.axis IN ('officials')" in count_sql
    gate = next(c for c in conn.calls if "proposition_area_summary" in c[0])
    assert gate[1][3] == ["officials"] and gate[1][4] == P1  # default: the topic's p1
    assert count_params[2] == P1
    assert body["proposition"] == P1 and [p["slug"] for p in body["propositions"]] == [P1, P2]


def test_requested_proposition_is_used_and_a_foreign_one_is_422(monkeypatch):
    resp, conn = _get(monkeypatch, {"proposition": P2})
    assert resp.json()["proposition"] == P2
    _, params = next(c for c in conn.calls if "AS read_meetings" in c[0])
    assert params[2] == P2
    resp, _ = _get(monkeypatch, {"proposition": "bike-lanes.p1-add-lane"})
    assert resp.status_code == 422


def test_bad_side_is_rejected(monkeypatch):
    resp, _ = _get(monkeypatch, {"side": "nobody"})
    assert resp.status_code == 422


def test_default_side_is_public(monkeypatch):
    resp, _ = _get(monkeypatch, {})
    assert resp.json()["side"] == "public"
