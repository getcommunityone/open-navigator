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


@pytest.fixture(autouse=True)
def _fresh_contest_cache():
    tr._contest_cache.clear()
    yield
    tr._contest_cache.clear()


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


def test_the_shared_count_reads_the_topics_own_meetings_once_each():
    """#5615: one row per meeting (not per recording), from the list behind the topic's meeting total."""
    sql = tr.v4_stance_ctes(TopicSide.public, "$3")
    assert tr.OWN_MEETINGS_SQL.format(topic="$1") in sql and "FROM topic_meeting m" in sql
    assert "coalesce(k.meeting_key, b.video_id)" in sql and "meeting_source_map k ON k.source_id = b.video_id" in sql
    # A caller's own list replaces the topic's whole one: it is not read twice.
    assert "FROM topic_meeting m" not in tr.v4_stance_ctes(TopicSide.public, "$3", own="scoped")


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
    v1_first, v1_items = topics.said_sql(None)
    v4_first, v4_items = topics.said_sql(TopicSide.council, P1)

    def lean(sql: str) -> str:
        """The part of the query the public's side comes from (what the body did reads both sources, #5615)."""
        return sql.split("),\n", 2)[2].split("action_older AS (", 1)[0]

    assert "topic_meeting_lean" in lean(v1_items) and "proposition_meeting_reading" not in lean(v1_items)
    assert "proposition_meeting_reading" in lean(v4_items) and "topic_meeting_lean" not in lean(v4_items)
    assert f"r.proposition_slug = '{P1}'" in v4_items and f"r.proposition_slug = '{P1}'" in v4_first
    # #2625: v4_read takes only the recordings of the meetings in scope, before its GROUP BY, for every side.
    for side in (TopicSide.public, TopicSide.council, TopicSide.all):
        items_sql, _ = topics.said_sql(side, P1)
        v4_read_sql = items_sql.split("v4_read AS (", 1)[1].split("GROUP BY", 1)[0]
        assert "r.video_id IN (SELECT w.video_id FROM scoped w" in v4_read_sql
    assert (topics._SAID_FIRST_PAGE_SQL, topics._SAID_ITEMS_SQL) == (v1_first, v1_items)


def test_places_v4_sql_overlays_v4_counts_not_the_lean_mart():
    sql = topics._places_v4_sql(TopicSide.public)
    # #2403: the topic mart can decide a name tie, but it never supplies the v4 counts.
    assert "proposition_meeting_reading" in sql and "v.against_meetings" in sql
    assert "p.public_against_meetings" not in sql
    assert "topic_place_meeting" not in sql.split("FROM grouped g")[1]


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
    gate = next(c for c in conn.calls if "proposition_area_summary" in c[0] and "a.axis" in c[0])
    # #2592: every question of the topic has a colour direction, so the default is All questions, merged by colour.
    assert gate[1][3] == ["officials"] and gate[1][4] == tr.ALL_QUESTIONS
    assert body["default_reason"] == "all_questions" and body["contested"] is False
    assert count_params[2] == tr.ALL_QUESTIONS
    assert body["proposition"] == tr.ALL_QUESTIONS and [p["slug"] for p in body["propositions"]] == [P1, P2]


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


# --- the contested default (#2101) --------------------------------------------------------------------------------
# Counts are test stand-ins shaped like proposition_area_summary rows, not warehouse figures.

SLUGS = [P1, P2, "homelessness-and-shelters.p3-x"]
P3 = SLUGS[2]


def s(slug: str, f: int, a: int, both: int = 0) -> dict[str, Any]:
    return {"proposition_slug": slug, "for_only_meetings": f, "against_only_meetings": a, "both_heard_meetings": both}


def test_pick_is_the_most_contested_and_both_heard_counts_for_each_side():
    assert tr.pick_most_contested([s(P1, 30, 2), s(P2, 20, 10), s(P3, 5, 5)], SLUGS) == (P3, 5, 5)
    assert tr.pick_most_contested([s(P1, 8, 0, 4), s(P2, 20, 0)], SLUGS) == (P1, 12, 4)


def test_pick_ties_go_to_more_positioned_meetings_then_registry_order():
    assert tr.pick_most_contested([s(P1, 5, 5), s(P2, 9, 9)], SLUGS) == (P2, 9, 9)
    assert tr.pick_most_contested([s(P2, 6, 6), s(P1, 6, 6)], SLUGS) == (P1, 6, 6)


def test_pick_needs_five_positioned_meetings():
    assert tr.pick_most_contested([s(P2, 2, 2)], SLUGS) is None
    assert tr.pick_most_contested([s(P2, 3, 2)], SLUGS) == (P2, 3, 2)


def test_pick_with_one_empty_side_is_not_a_contest():
    assert tr.pick_most_contested([s(P1, 8, 0)], SLUGS) is None
    assert tr.pick_most_contested([], SLUGS) is None


class _ScopeConn:
    def __init__(self, slugs, summary):
        self.slugs, self.summary, self.calls = slugs, summary, []

    async def fetch(self, sql, *params):
        if "proposition_meeting_reading" in sql:
            return [{"proposition_slug": x} for x in self.slugs]
        self.calls.append((sql, params))
        return self.summary


def _scoped(summary, requested=None, **scope):
    tr._contest_cache.clear()
    conn = _ScopeConn(SLUGS, summary)
    return asyncio.run(tr.resolve_proposition(conn, 100018, requested, **scope)), conn


def c(slug: str, teal: int, red: int, f: int = 0, a: int = 0) -> dict[str, Any]:
    return {**s(slug, f, a), "teal_areas": teal, "red_areas": red}


def test_default_follows_the_scope_and_reads_the_right_mart():
    # The nation: states coloured each way (#2123).
    ch, conn = _scoped([c(P1, 22, 0), c(P3, 6, 9)])
    assert (ch.slug, ch.default_reason, ch.contested, ch.contested_counts, ch.count_unit) == (
        P3, "most_coloured", True, (6, 9), "areas"
    )
    assert ch.response_fields()["contested_counts"] == {"for": 6, "against": 9}
    assert "area_level = 'state'" in conn.calls[0][0] and conn.calls[0][1] == (100018, None, tr.COLOUR_MIN_MEETINGS)
    # A state: its places coloured each way.
    _, conn = _scoped([c(P2, 3, 3)], state_code="CA")
    assert "proposition_place_summary" in conn.calls[0][0] and conn.calls[0][1] == (100018, "CA", tr.COLOUR_MIN_MEETINGS)
    # A county and a town keep the #2101 contested score on summed meetings.
    _, conn = _scoped([s(P2, 9, 9)], county_geoid="06037")
    assert conn.calls[0][1] == (100018, "county", "06037")
    ch, conn = _scoped([s(P2, 9, 9)], state_code="CA", city_like="fresno")
    assert "proposition_place_summary" in conn.calls[0][0] and conn.calls[0][1] == (100018, "CA", "fresno")
    assert (ch.default_reason, ch.count_unit) == ("most_contested", "meetings")


def test_most_coloured_prefers_both_sides_then_more_colour():
    # 6 + 9 + 2*6 = 27 beats 22 + 0 = 22: a question both colours show up on wins.
    assert tr.pick_most_coloured([c(P1, 22, 0), c(P3, 6, 9)], SLUGS) == (P3, 6, 9)
    # One-sided everywhere still opens on the most coloured (the map shows real green, not grey).
    assert tr.pick_most_coloured([c(P1, 32, 0), c(P2, 11, 0)], SLUGS) == (P1, 32, 0)
    # Ties go to the contested meeting score, then registry order.
    assert tr.pick_most_coloured([c(P1, 3, 3, 10, 1), c(P2, 3, 3, 5, 5)], SLUGS) == (P2, 3, 3)
    assert tr.pick_most_coloured([c(P2, 3, 3), c(P1, 3, 3)], SLUGS) == (P1, 3, 3)
    assert tr.pick_most_coloured([c(P1, 0, 0)], SLUGS) is None


def test_one_sided_colour_is_not_called_contested():
    ch, _ = _scoped([c(P1, 32, 0)])
    assert (ch.slug, ch.default_reason, ch.contested) == (P1, "most_coloured", False)


def test_fallback_to_p1_when_nothing_is_contested():
    for summary in ([], [c(P2, 0, 0)]):
        ch, _ = _scoped(summary, state_code="AL")
        assert (ch.slug, ch.default_reason, ch.contested, ch.contested_counts) == (P1, "fallback_p1", False, None)
    for summary in ([], [s(P2, 2, 2)], [s(P2, 8, 0)]):
        ch, _ = _scoped(summary, state_code="AL", city_like="selma")
        assert (ch.slug, ch.default_reason, ch.contested, ch.contested_counts) == (P1, "fallback_p1", False, None)


def test_explicit_proposition_wins_and_skips_the_pick():
    c, conn = _scoped([s(P3, 15, 15)], requested=P2)
    assert (c.slug, c.default_reason) == (P2, "explicit")
    assert conn.calls == []


def test_pick_is_cached_per_scope():
    tr._contest_cache.clear()
    conn = _ScopeConn(SLUGS, [s(P3, 15, 15)])
    for _ in range(2):
        asyncio.run(tr.resolve_proposition(conn, 100018, None, state_code="CA"))
    assert len(conn.calls) == 1


def test_pick_reads_only_publishable_summary_rows():
    # An unpublishable best candidate would open a map that is gated blank while claiming a contest (#2106 review).
    _, conn = _scoped([s(P2, 9, 9)], state_code="CA")
    assert "AND publishable" in conn.calls[0][0]
    _, conn = _scoped([s(P2, 9, 9)], state_code="CA", city_like="fresno")
    assert "publishable" in conn.calls[0][0]


class _BrokenSummaryConn(_ScopeConn):
    async def fetch(self, sql, *params):
        if "proposition_meeting_reading" in sql:
            return [{"proposition_slug": x} for x in self.slugs]
        raise tr.asyncpg.exceptions.UndefinedTableError("relation does not exist")


def test_unreadable_summary_is_unavailable_not_uncontested_and_not_cached():
    tr._contest_cache.clear()
    c = asyncio.run(tr.resolve_proposition(_BrokenSummaryConn(SLUGS, []), 100018, None, state_code="CA"))
    assert (c.slug, c.default_reason, c.contested) == (P1, "unavailable", False)
    assert tr._contest_cache == {}


def test_contest_cache_is_capped(monkeypatch):
    tr._contest_cache.clear()
    monkeypatch.setattr(tr, "_CONTEST_CACHE_MAX", 3)
    conn = _ScopeConn(SLUGS, [s(P3, 15, 15)])
    for i in range(10):
        asyncio.run(tr.resolve_proposition(conn, 100018, None, state_code="CA", city_like=f"town{i}"))
    assert len(tr._contest_cache) <= 3


def test_default_proposition_endpoint_returns_the_scope_pick(monkeypatch):
    topics_mod = topics
    seen: dict[str, Any] = {}

    async def fake_resolve(conn, topic_id, requested, *, state_code=None, city_like=None, county_geoid=None):
        seen.update(topic_id=topic_id, requested=requested, state_code=state_code, city_like=city_like)
        return tr.PropositionChoice(
            slug=P3, propositions=((P1, "one"), (P3, "three")), default_reason="most_contested", contested=True,
            contested_counts=(15, 15),
        )

    class _Acq:
        async def __aenter__(self):
            return object()

        async def __aexit__(self, *a):
            return False

    class _Pool:
        def acquire(self):
            return _Acq()

    async def fake_pool():
        return _Pool()

    monkeypatch.setattr(topics_mod.readings, "resolve_proposition", fake_resolve)
    monkeypatch.setattr(topics_mod, "get_db_pool", fake_pool)
    app = FastAPI()
    app.include_router(topics.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/topics/100018/default-proposition", params={"state": "ca", "city": "Fresno"})

    resp = asyncio.run(go())
    assert resp.status_code == 200
    body = resp.json()
    assert (body["proposition"], body["default_reason"], body["contested_counts"]) == (P3, "most_contested", {"for": 15, "against": 15})
    assert seen["state_code"] == "CA" and seen["city_like"] and seen["requested"] is None


# --- #2592: All questions, merged by colour ------------------------------------------------------------------------

DC1, DC3 = "data-centers.p1-approve-project", "data-centers.p3-mitigation"  # support, restrict
BIKE = ["bike-lanes.p1-add-lane", "bike-lanes.p2-remove-lane"]  # no hand-set direction


def test_direction_table_equals_the_web_app_table():
    """api PROPOSITION_DIRECTION mirrors web_app/src/utils/propositionColor.ts exactly (slug -> support | restrict)."""
    import pathlib
    import re as _re

    ts = (pathlib.Path(__file__).resolve().parents[1] / "web_app/src/utils/propositionColor.ts").read_text()
    body = ts.split("PROPOSITION_DIRECTION", 1)[1].split("\n}\n", 1)[0]
    web = dict(_re.findall(r"'([a-z0-9.\-]+)':\s*(support|restrict)\(", body))
    assert web and web == tr.PROPOSITION_DIRECTION


def test_all_questions_turns_a_restrict_question_round():
    # For a support question is teal; for a restrict question (conditions on the data center) is red.
    assert tr.all_questions_side_stance(TopicSide.public, [(DC1, P, "for_only", True)]) == "for"
    assert tr.all_questions_side_stance(TopicSide.public, [(DC3, P, "for_only", True)]) == "against"
    assert tr.all_questions_side_stance(TopicSide.public, [(DC3, P, "against_only", True)]) == "for"
    assert tr.colour_side(DC3, "for") == "against" and tr.colour_side(DC1, "for") == "for"


def test_all_questions_counts_a_meeting_with_both_sides_as_split():
    # Teal on p1 and red on p3 (for its conditions) in one meeting: split, not a cancel-out and not two meetings.
    rows = [(DC1, P, "for_only", True), (DC3, P, "for_only", True)]
    assert tr.all_questions_side_stance(TopicSide.public, rows) == "split"
    # Both teal-side (for p1, against p3's conditions) stays teal.
    same = [(DC1, P, "for_only", True), (DC3, P, "against_only", True)]
    assert tr.all_questions_side_stance(TopicSide.public, same) == "for"
    # Silent and thin readings follow the usual rule.
    assert tr.all_questions_side_stance(TopicSide.public, [(DC1, P, "did_not_speak", True), (DC3, P, "for_only", False)]) == "silent"


def test_all_questions_sql_swaps_only_the_restrict_slugs():
    sql = tr.v4_stance_ctes(TopicSide.public, "$3")
    assert "$3::text = 'all' OR r.proposition_slug = $3::text" in sql
    assert f"'{DC3}'" in sql and f"'{DC1}'" not in sql  # only restrict slugs are listed for the swap
    assert "has_enough" in sql
    assert "$4::text = 'all'" in tr.PLACE_GATE_SQL and "$5::text = 'all'" in tr.AREA_GATE_SQL
    area = tr.all_area_gate_sql()
    assert "jurisdiction_county_crosswalk" in area and "bool_or(g.publishable)" in area and "$5::text = 'all'" in area
    assert "for_m" in tr.divergence_all_src_sql()


def test_all_questions_is_the_default_only_where_every_question_has_a_direction():
    assert tr.merges_by_colour([DC1, DC3]) and not tr.merges_by_colour([DC1, BIKE[0]]) and not tr.merges_by_colour([])
    ch = _resolve([DC1, DC3], None, topic_id=100001)
    assert (ch.slug, ch.default_reason) == ("all", "all_questions")
    assert _resolve([DC1, DC3], "all", topic_id=100001).slug == "all"
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as e:
        _resolve(BIKE, "all", topic_id=100020)
    assert e.value.status_code == 422
    assert _resolve(BIKE, None, topic_id=100020).slug == BIKE[0]  # no direction: the per-question default stays
    assert _resolve([], "all") is None  # a v1 topic: nothing to merge


def test_all_questions_area_rows_use_merged_silent_and_summary_presence():
    row = {
        "area_id": "01003", "area_name": "Baldwin County", "axis": P, "meetings_read": 6, "meetings_enough_evidence": 4,
        "for_only_meetings": 0, "against_only_meetings": 1, "both_heard_meetings": 0, "silent_meetings": 3,
        "meets_floor": False, "validation_passed": True, "publishable": False, "has_summary": True,
    }
    a = topics._area_reading(row, "county")
    assert (a.against_meetings, a.silent_meetings, a.publish_reason) == (1, 3, "below_floor")
    assert tr.publish_gate({**row, "has_summary": False}) == (False, "no_reading")
