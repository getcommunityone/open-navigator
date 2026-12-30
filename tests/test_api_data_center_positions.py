"""GET /api/data-centers/positions (#930): who spoke for and against, and the recorded votes.

The DB layer is mocked: ``get_db_pool`` returns a fake pool that records SQL and params and
returns canned rows (totals for the totals query, quotes otherwise). The rows are test
stand-ins; the rule for which comments and votes count lives in dbt.
"""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api import topic_readings as readings
from api.routes import data_centers
from api.topic_actions import actions_sql

PATH = "/api/data-centers/positions"
OFFICIAL_ACTION_ZERO = {"official_action_for_meetings": 0, "official_action_against_meetings": 0}  # #1136


class _Conn:
    def __init__(
        self, totals=None, quotes=None, by_state=None, error: Exception | None = None,
        lean=None, lean_error: Exception | None = None, lean_totals=None,
        by_place=None, caption_by_place=None, caption_by_state=None, shared=None,
    ):
        #: #5615: rows of the shared readings, keyed "slugs", "spoke", "actions", "town" and "here"; none = no newer reading.
        self.shared = shared or {}
        self.by_place = by_place or []
        self.caption_by_place = caption_by_place or []
        self.caption_by_state = caption_by_state or []
        self.lean_totals = lean_totals or []
        self.lean = lean or []
        self.lean_error = lean_error
        self.totals = totals or []
        self.quotes = quotes or []
        self.by_state = by_state or []
        self.error = error
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.error:
            raise self.error
        if sql == readings._TOPIC_PROPOSITIONS_SQL:
            return self.shared.get("slugs", [])
        if sql == readings.v4_counts_by("state_code", readings.TopicSide.public):
            return self.shared["spoke"]
        if sql == actions_sql(True):
            return self.shared["actions"]
        if "proposition_meeting_reading" in sql:
            return self.shared["town"]
        if sql.startswith("SELECT l.video_id FROM data_center_meeting_lean l WHERE"):
            return self.shared["here"]
        if "data_center_meeting_lean" in sql:
            if self.lean_error:
                raise self.lean_error
            return self.lean_totals if "AS stopped_meetings" in sql else self.lean
        if "GROUP BY m.jurisdiction_id" in sql:  # #2400 by_place
            return self.caption_by_place if "FROM data_center_comment" in sql else self.by_place
        if "GROUP BY c.state_code" in sql:
            return self.caption_by_state
        if "GROUP BY p.state_code" in sql:
            return self.by_state
        return self.totals if "FROM data_center_meeting_position" in sql else self.quotes


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *_):
        return None


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


@pytest.fixture
def get(monkeypatch):
    def _get(conn: _Conn, params: dict[str, Any] | None = None) -> httpx.Response:
        async def pool():
            return _Pool(conn)

        monkeypatch.setattr(data_centers, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(data_centers.router, prefix="/api")

        async def go():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.get(PATH, params=params)

        return asyncio.run(go())

    return _get


def _totals(**kw) -> dict[str, Any]:
    base = dict(
        meetings_reviewed=4, meetings=3, speakers_for=1, speakers_against=4, speakers_question=1,
        speakers_neutral=1, decisions_with_tally=2, votes_for=9, votes_against=3,
    )
    base.update(kw)
    return base


def _quote(side: str, **kw) -> dict[str, Any]:
    base = dict(
        public_comment_id=f"c-{side}", stance_bucket=side, quote="It will drain our wells.",
        speaker_role="Resident", jurisdiction_name="Testville", state_code="AL",
        meeting_date=date(2026, 3, 2), video_url="https://www.youtube.com/watch?v=vidA",
        start_seconds=200.0, decision_headline="Rezoning for a data center campus",
        match_basis="data_center_decision", side_rank=1,
    )
    base.update(kw)
    return base


def test_city_scope_totals_quotes_and_bound_params(get) -> None:
    conn = _Conn(totals=[_totals()], quotes=[_quote("against"), _quote("for"), _quote("question")])
    resp = get(conn, {"state": "Alabama", "city": "Testville"})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["scope"] == {
        "level": "city", "state_code": "AL", "state": "Alabama", "city": "Testville", "jurisdiction_id": None,
        "jurisdiction_type": "city",
        "county_geoid": None,
        "county": None,
    }
    assert body["available"] is True
    assert body["totals"] == {
        "meetings": 3, "meetings_reviewed": 4, "speakers_for": 1, "speakers_against": 4,
        "speakers_question": 1, "speakers_neutral": 1, "decisions_with_tally": 2,
        "votes_for": 9, "votes_against": 3,
    }
    assert set(body["quotes"]) == {"for", "against", "question"}
    (q,) = body["quotes"]["against"]
    assert set(q) >= {
        "public_comment_id", "quote", "speaker_role", "jurisdiction_name", "state_code",
        "meeting_date", "video_url", "start_seconds",
    }
    assert q["jump_url"] == "https://www.youtube.com/watch?v=vidA&t=200s"
    assert "stance_bucket" not in q and "side_rank" not in q
    totals_sql, params = conn.calls[0]
    assert "p.state_code = $1" in totals_sql and "btrim(p.jurisdiction_name)" in totals_sql and "') = $2" in totals_sql
    assert params == ("AL", "testville")
    quotes_sql, quote_params = conn.calls[1]
    assert quote_params == ("AL", "testville", 3) and "q.side_rank <= $3" in quotes_sql


def test_votes_are_null_not_zero_when_no_tally_is_recorded(get) -> None:
    conn = _Conn(totals=[_totals(decisions_with_tally=0, votes_for=None, votes_against=None)])
    totals = get(conn).json()["totals"]
    assert totals["decisions_with_tally"] == 0
    assert totals["votes_for"] is None and totals["votes_against"] is None
    # even if a row carried a stray 0, no tally means no vote figure
    conn = _Conn(totals=[_totals(decisions_with_tally=0, votes_for=0, votes_against=0)])
    totals = get(conn).json()["totals"]
    assert totals["votes_for"] is None and totals["votes_against"] is None


def test_quotes_only_counted_speakers_with_their_own_words() -> None:
    scope = data_centers.build_scope(None, None, None)
    totals_sql, params, quotes_sql, quote_params = data_centers.build_position_queries(scope, 2)
    assert "WHERE TRUE" in totals_sql and params == [] and quote_params == [2]
    assert "p.is_counted" in quotes_sql and "p.quote IS NOT NULL" in quotes_sql
    assert "p.stance_bucket IN ('for', 'against', 'question')" in quotes_sql
    # the route reads the two marts only; the rule itself is in dbt
    assert "public_comment p" in quotes_sql and "FROM data_center_public_comment" in quotes_sql
    assert "vote_tally" not in totals_sql + quotes_sql and "~*" not in totals_sql + quotes_sql


def test_every_match_basis_the_rule_emits_is_served(get) -> None:
    # #932 added data_center_item and same_item to int_data_center__public_comment; a quote with
    # either must serialize instead of failing validation (a 500 for the whole scope).
    conn = _Conn(totals=[_totals()], quotes=[
        _quote("against", public_comment_id="c1", match_basis="same_item",
               decision_headline="Phoenix Mart PAD major amendment tabled"),
        _quote("for", public_comment_id="c2", match_basis="data_center_item",
               decision_headline="Approve Data Center Ordinance"),
        _quote("question", public_comment_id="c3", match_basis="own_words", decision_headline=None),
    ])
    resp = get(conn)
    assert resp.status_code == 200, resp.text
    quotes = resp.json()["quotes"]
    assert quotes["against"][0]["match_basis"] == "same_item"
    assert quotes["against"][0]["decision_headline"] == "Phoenix Mart PAD major amendment tabled"
    assert quotes["for"][0]["match_basis"] == "data_center_item"
    assert quotes["question"][0]["match_basis"] == "own_words"


def test_untimed_quote_has_no_jump(get) -> None:
    conn = _Conn(totals=[_totals()], quotes=[_quote("for", start_seconds=None)])
    (q,) = get(conn).json()["quotes"]["for"]
    assert q["start_seconds"] is None and q["jump_url"] is None


def test_missing_mart_is_unavailable_not_zero(get) -> None:
    resp = get(_Conn(error=asyncpg.exceptions.UndefinedTableError("no relation")), {"state": "AL"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["available"] is False and body["scope"]["state_code"] == "AL"
    assert all(v is None for v in body["totals"].values())
    assert body["quotes"] == {"for": [], "against": [], "question": []}
    assert body["by_state"] == []


def test_limit_is_bounded(get) -> None:
    assert get(_Conn(), {"limit": 0}).status_code == 422
    assert get(_Conn(), {"limit": 11}).status_code == 422


def test_other_errors_are_500(get) -> None:
    assert get(_Conn(error=RuntimeError("boom"))).status_code == 500


def _state(code: str, **kw) -> dict[str, Any]:
    base = dict(state_code=code, speakers_for=0, speakers_against=0, speakers_question=0, speakers_neutral=0, meetings=1)
    base.update(kw)
    return base


def test_by_state_is_national_even_on_a_scoped_page(get) -> None:
    # #1087: the home map needs every state's split, so the per-state query never takes the scope.
    rows = [_state("AZ", speakers_against=11, speakers_question=1, meetings=3), _state("TX", speakers_for=2, meetings=2)]
    conn = _Conn(totals=[_totals()], by_state=rows)
    resp = get(conn, {"state": "AL", "city": "Testville"})
    assert resp.status_code == 200, resp.text
    assert resp.json()["by_state"] == [{**r, "public_against_meetings": 0, "disagreement_meetings": 0, **OFFICIAL_ACTION_ZERO} for r in rows]
    (sql, params) = next(c for c in conn.calls if "GROUP BY p.state_code" in c[0])
    assert params == ()
    assert "$1" not in sql and "btrim(" not in sql
    assert "FROM data_center_meeting_position" in sql and "p.state_code IS NOT NULL" in sql


def test_by_state_defaults_to_empty(get) -> None:
    assert get(_Conn(totals=[_totals()])).json()["by_state"] == []


def test_by_state_carries_jev_lean_counts_nationally(get) -> None:
    """#1117: public-against and disagreement meetings per state, never narrowed by the scope. A state with lean
    counts but no speaker row still gets a row (0 speakers) so the map can tint it."""
    rows = [_state("AZ", speakers_against=11, meetings=3)]
    lean = [
        {"state_code": "AZ", "public_against_meetings": 2, "disagreement_meetings": 0},
        {"state_code": "GA", "public_against_meetings": 9, "disagreement_meetings": 2, **OFFICIAL_ACTION_ZERO},
    ]
    conn = _Conn(totals=[_totals()], by_state=rows, lean=lean)
    body = get(conn, {"state": "AL", "city": "Testville"}).json()
    by = {s["state_code"]: s for s in body["by_state"]}
    assert [s["state_code"] for s in body["by_state"]] == ["AZ", "GA"]
    assert by["AZ"]["speakers_against"] == 11 and by["AZ"]["public_against_meetings"] == 2
    assert by["GA"] == {**_state("GA", meetings=0), "public_against_meetings": 9, "disagreement_meetings": 2, **OFFICIAL_ACTION_ZERO}
    (sql, params) = next(c for c in conn.calls if "GROUP BY l.state_code" in c[0])
    assert params == () and "$1" not in sql
    assert "mostly_supported" not in sql and "mixed" not in sql


def test_by_state_lean_missing_table_is_zero_not_a_failure(get) -> None:
    err = asyncpg.exceptions.UndefinedTableError("relation \"data_center_meeting_lean\" does not exist")
    rows = [_state("AZ", speakers_against=1)]
    resp = get(_Conn(totals=[_totals()], by_state=rows, lean_error=err))
    assert resp.status_code == 200, resp.text
    assert resp.json()["available"] is True
    assert resp.json()["by_state"] == [{**rows[0], "public_against_meetings": 0, "disagreement_meetings": 0, **OFFICIAL_ACTION_ZERO}]


def _lean_totals(**kw) -> dict[str, Any]:
    base = dict(
        public_against_meetings=12, public_against_states=5, stopped_meetings=4,
        disagreement_meetings=3, disagreement_states=2,
        official_action_for_meetings=0, official_action_against_meetings=0, excluded_no_item_meetings=0,
        public_for_meetings=2, public_mixed_meetings=1, public_spoke_meetings=15,
    )
    base.update(kw)
    return base


def test_lean_totals_are_national_even_on_a_scoped_page(get) -> None:
    """#1122: the home hero's AI-reading totals never take the scope."""
    conn = _Conn(totals=[_totals()], lean_totals=[_lean_totals()])
    resp = get(conn, {"state": "AL", "city": "Testville"})
    assert resp.status_code == 200, resp.text
    assert resp.json()["lean_totals"] == _lean_totals()
    (sql, params) = next(c for c in conn.calls if "AS stopped_meetings" in c[0])
    assert params == () and "$1" not in sql and "btrim(" not in sql
    assert "'tabled_or_deferred', 'denied', 'moratorium'" in sql
    assert "l.public_against" in sql and "l.officials_sided_against_public" in sql


def test_lean_totals_null_when_table_missing(get) -> None:
    err = asyncpg.exceptions.UndefinedTableError("relation \"data_center_meeting_lean\" does not exist")
    resp = get(_Conn(totals=[_totals()], lean_error=err))
    assert resp.status_code == 200, resp.text
    assert resp.json()["available"] is True
    assert resp.json()["lean_totals"] is None


def test_lean_totals_null_values_become_zero(get) -> None:
    row = _lean_totals(stopped_meetings=None)
    body = get(_Conn(totals=[_totals()], lean_totals=[row])).json()
    assert body["lean_totals"]["stopped_meetings"] == 0


def test_lean_totals_other_leans_use_the_confident_threshold() -> None:
    """#1134: for, mixed and spoke counts take the same P >= 0.7 as public_against, and spoke leaves out no-comment."""
    from api.routes.data_centers import LEAN_TOTALS_SQL

    sql = LEAN_TOTALS_SQL
    for col in ("public_for_meetings", "public_mixed_meetings", "public_spoke_meetings"):
        assert f"AS {col}" in sql
    assert "l.public_lean = 'mostly_supported' AND coalesce(l.public_lean_p, 0) >= 0.7" in sql
    assert "l.public_lean = 'mixed' AND coalesce(l.public_lean_p, 0) >= 0.7" in sql
    assert "l.public_lean IN ('mostly_opposed', 'mostly_supported', 'mixed') AND coalesce(l.public_lean_p, 0) >= 0.7" in sql
    assert "no_public_comment_on_data_center" not in sql


def test_lean_totals_serve_the_other_leans(get) -> None:
    body = get(_Conn(totals=[_totals()], lean_totals=[_lean_totals(public_mixed_meetings=None)])).json()
    assert body["lean_totals"]["public_for_meetings"] == 2
    assert body["lean_totals"]["public_mixed_meetings"] == 0
    assert body["lean_totals"]["public_spoke_meetings"] == 15


def test_scope_lean_totals_take_the_state_and_city(get) -> None:
    """#1134: the scoped AI-reading totals narrow by state and city the way the speaker totals do."""
    conn = _Conn(totals=[_totals()], lean_totals=[_lean_totals()])
    resp = get(conn, {"state": "AL", "city": "Tuscaloosa"})
    assert resp.status_code == 200, resp.text
    assert resp.json()["scope_lean_totals"] == _lean_totals()
    calls = [c for c in conn.calls if "AS stopped_meetings" in c[0]]
    assert len(calls) == 2
    sql, params = calls[1]
    assert params == ("AL", "tuscaloosa")
    assert "l.state_code = $1" in sql and "btrim(l.jurisdiction_name)" in sql and "') = $2" in sql


def _spoke(code: str, against: int, for_: int, split: int) -> dict[str, Any]:
    return {"state_code": code, "read_meetings": 9, "against_meetings": against, "for_meetings": for_,
            "split_meetings": split, "silent_meetings": 9 - against - for_ - split}


def test_the_public_and_stopped_counts_are_the_ones_every_screen_shares(get) -> None:
    """#5615: the older reading's public and stopped counts never reach the page; the officials' figures stay."""
    shared = {
        "slugs": [{"proposition_slug": "data-centers.p1-approve-project"}],
        "spoke": [_spoke("AL", 3, 1, 0), _spoke("GA", 2, 0, 1), _spoke("OH", 0, 1, 0)],
        "actions": [{"video_id": v, "action": a} for v, a in (("a", "denied"), ("b", "moratorium"), ("c", "approved"), ("d", "tabled_or_deferred"))],
        "town": [{"public_against_meetings": 1, "public_for_meetings": 0, "public_split_meetings": 0, "public_against_states": 1}],
        "here": [{"video_id": "b"}, {"video_id": "c"}],
    }
    older = [{"state_code": "AL", "public_against_meetings": 40, "disagreement_meetings": 2, **OFFICIAL_ACTION_ZERO},
             {"state_code": "TX", "public_against_meetings": 7, "disagreement_meetings": 0, **OFFICIAL_ACTION_ZERO}]
    conn = _Conn(totals=[_totals()], lean=older, lean_totals=[_lean_totals()], shared=shared)
    body = get(conn, {"state": "AL", "city": "Tuscaloosa"}).json()
    us, town = body["lean_totals"], body["scope_lean_totals"]
    assert (us["public_against_meetings"], us["public_for_meetings"], us["public_mixed_meetings"]) == (5, 2, 1)
    assert (us["public_spoke_meetings"], us["public_against_states"], us["stopped_meetings"]) == (8, 2, 3)
    assert (town["public_against_meetings"], town["public_spoke_meetings"], town["stopped_meetings"]) == (1, 1, 1)
    assert us["disagreement_meetings"] == town["disagreement_meetings"] == _lean_totals()["disagreement_meetings"]
    states = {s["state_code"]: s["public_against_meetings"] for s in body["by_state"]}
    assert states == {"AL": 3, "GA": 2, "TX": 0}  # the map's states add up to the nation's figure
    assert next(s for s in body["by_state"] if s["state_code"] == "AL")["disagreement_meetings"] == 2


def test_scope_lean_totals_nationally_reuse_the_national_query(get) -> None:
    conn = _Conn(totals=[_totals()], lean_totals=[_lean_totals()])
    body = get(conn).json()
    assert body["scope_lean_totals"] == body["lean_totals"] == _lean_totals()
    assert len([c for c in conn.calls if "AS stopped_meetings" in c[0]]) == 1


def test_scope_lean_totals_null_when_table_missing(get) -> None:
    err = asyncpg.exceptions.UndefinedTableError("relation \"data_center_meeting_lean\" does not exist")
    body = get(_Conn(totals=[_totals()], lean_error=err), {"state": "AL"}).json()
    assert body["available"] is True and body["scope_lean_totals"] is None


def test_named_speakers_come_first_and_per_state_ranks_within_each_state() -> None:
    # Owner, 2026-11-26: the home map should say who spoke ("Rob D.") wherever the record has a name.
    scope = data_centers.build_scope(None, None, None)
    _, _, side_sql, side_params = data_centers.build_position_queries(scope, 10)
    assert "PARTITION BY p.stance_bucket ORDER BY ((to_jsonb(p) ->> 'speaker_display_name') IS NULL)" in side_sql
    assert side_params == [10]
    _, _, state_sql, state_params = data_centers.build_position_queries(scope, 10, per_state=3)
    assert "PARTITION BY p.state_code, p.stance_bucket ORDER BY" in state_sql
    assert state_params == [3]


def test_per_state_is_bounded(get) -> None:
    conn = _Conn(totals=[_totals()])
    assert get(conn, {"per_state": data_centers.POSITION_QUOTES_PER_STATE_MAX + 1}).status_code == 422


def test_lean_by_state_and_totals_drop_no_item_meetings_and_count_officials_action() -> None:
    """#1136: no-item meetings leave the per-state counts; officials' action is counted where the public didn't
    comment; both read through to_jsonb so an older serving copy keeps working (#1207)."""
    from api.routes.data_centers import LEAN_BY_STATE_SQL, LEAN_TOTALS_SQL

    assert "NOT coalesce((to_jsonb(l) ->> 'excluded_no_item')::boolean, false)" in LEAN_BY_STATE_SQL
    for sql in (LEAN_BY_STATE_SQL, LEAN_TOTALS_SQL):
        assert "AS official_action_for_meetings" in sql and "AS official_action_against_meetings" in sql
    assert "AS excluded_no_item_meetings" in LEAN_TOTALS_SQL
    assert LEAN_TOTALS_SQL.count("NOT coalesce((to_jsonb(l) ->> 'excluded_no_item')::boolean, false)") == 3
    assert "l.excluded_no_item" not in LEAN_BY_STATE_SQL + LEAN_TOTALS_SQL


def test_lean_totals_count_only_meetings_in_a_state() -> None:
    """#1772: the nation's lean totals leave out a meeting with no state, like the states' rows, so they agree."""
    from api.routes.data_centers import (
        LEAN_TOTALS_SQL,
        JobClaimScope,
        build_scope_lean_totals_query,
    )

    assert LEAN_TOTALS_SQL.rstrip().endswith("WHERE l.state_code IS NOT NULL")
    sql, params = build_scope_lean_totals_query(JobClaimScope(level="state", state_code="GA"))
    assert "l.state_code IS NOT NULL AND l.state_code = $1" in sql and params == ["GA"]
    assert sql.count("FROM data_center_meeting_lean l WHERE") == 1


class _NoVideoKindConn(_Conn):
    """A serving copy without meeting_video_kind: any query that names it fails, as Postgres would."""

    async def fetch(self, sql: str, *params: Any):
        if "meeting_video_kind" in sql:
            self.calls.append((sql, params))
            raise asyncpg.exceptions.UndefinedTableError('relation "meeting_video_kind" does not exist')
        return await super().fetch(sql, *params)


def test_quotes_fall_back_to_ungated_without_meeting_video_kind(get) -> None:
    """#1246: the gate is skipped, not the quotes, on a serving copy that hasn't published meeting_video_kind."""
    conn = _NoVideoKindConn(totals=[_totals()], quotes=[_quote("against")])
    resp = get(conn, {"state": "AL"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["available"] is True
    assert [q["quote"] for q in body["quotes"]["against"]] == ["It will drain our wells."]
    gated = [s for s, _ in conn.calls if "meeting_video_kind" in s]
    assert gated and all("k.is_public_meeting IS NOT FALSE" in s for s in gated)


def test_quotes_sql_gates_on_real_public_meetings() -> None:
    scope = data_centers.JobClaimScope(level="national", state_code=None, state=None, city=None)
    for per_state in (0, 3):
        _t, _p, quotes_sql, _qp = data_centers.build_position_queries(scope, 3, per_state)
        assert "LEFT JOIN meeting_video_kind k ON k.video_id = p.video_id" in quotes_sql
        assert "k.is_public_meeting IS NOT FALSE" in quotes_sql
        _t, _p, cap_sql, _qp = data_centers.build_caption_shape_queries(scope, 3, per_state)
        assert "LEFT JOIN meeting_video_kind k ON k.video_id = c.video_id" in cap_sql


# --- #2400: by_place, the drilled state's speakers per government ------------------------------------------------


def _place(jid: str, **kw) -> dict[str, Any]:
    base = dict(
        jurisdiction_id=jid, jurisdiction_name=f"Place {jid}", speakers_for=0, speakers_against=0,
        speakers_question=0, speakers_neutral=0, meetings=1,
    )
    base.update(kw)
    return base


def test_by_place_sql_groups_the_same_rows_by_government() -> None:
    sql = data_centers.POSITION_BY_PLACE_SQL
    assert "FROM data_center_meeting_position p WHERE p.state_code = $1" in sql
    assert "GROUP BY p.jurisdiction_name" in sql and "GROUP BY m.jurisdiction_id" in sql
    # The mart has no government id: the name is matched to jurisdictions like GET /api/topics/{id}/places.
    assert "FROM jurisdictions j WHERE j.state_code = $1" in sql
    assert "b.norm_name = j.norm_name" in sql
    assert "(j.jurisdiction_type = 'county' AND j.geoid IS NOT NULL)" in sql
    assert "$2" not in sql
    cap = data_centers.CAPTION_SHAPE_BY_PLACE_SQL
    assert "FROM data_center_comment c WHERE c.state_code = $1" in cap
    assert "c.stance_shape IN ('clear_for', 'clear_against')" in cap
    assert "count(DISTINCT c.meeting_speaker_id) FILTER (WHERE c.stance_shape = 'clear_against')" in cap


def test_by_place_sql_name_rule_matches_topic_places() -> None:
    # The ids must line up with the places rows the front end merges into, so the name rule is the same.
    from api.routes import topics

    for frag in (
        "'^(city|town|village|borough)\\s+of\\s+', '', 'i'",
        "'\\s+(city|town|village|borough|municipality)$', '', 'i'",
        "~ '\\m(county|parish)\\M'",
    ):
        assert frag in data_centers.POSITION_BY_PLACE_SQL
        assert frag in topics._TOPIC_PLACES_YOY_SQL


def test_both_position_sources_prefer_the_same_government_as_topic_places() -> None:
    """A topic match must beat even an exact spelling when two drawable governments share a name."""
    from api.routes import topics
    from api.routes.jurisdiction_match import jurisdiction_match_ctes

    for sql in (data_centers.POSITION_BY_PLACE_SQL, data_centers.CAPTION_SHAPE_BY_PLACE_SQL):
        assert "LEFT JOIN topic_place_meeting p" in sql
        assert f"p.topic_id = {data_centers.DATA_CENTER_TOPIC_ID} AND p.state_code = $1" in sql
        assert sql.index("(p.jurisdiction_id IS NOT NULL) DESC") < sql.index("(b.exact_name = j.exact_name) DESC")

    match = jurisdiction_match_ctes(state_sql="$2", topic_sql="$1")
    assert match in topics._TOPIC_PLACES_YOY_SQL
    assert match in topics._places_v4_sql(topics.TopicSide.public, recorded=True)
    positions = jurisdiction_match_ctes(state_sql="$1", topic_sql=str(data_centers.DATA_CENTER_TOPIC_ID))
    assert positions in data_centers.POSITION_BY_PLACE_SQL
    assert positions in data_centers.CAPTION_SHAPE_BY_PLACE_SQL


def test_positions_keep_both_place_queries_without_topic_mart(get) -> None:
    class NoTopicMart(_Conn):
        async def fetch(self, sql: str, *params: Any):
            if "topic_place_meeting" in sql:
                self.calls.append((sql, params))
                raise asyncpg.exceptions.UndefinedTableError('relation "topic_place_meeting" does not exist')
            return await super().fetch(sql, *params)

    rows = [_place("j1", speakers_against=1)]
    conn = NoTopicMart(totals=[_totals()], by_place=rows)
    assert get(conn, {"state": "AL"}).json()["by_place"] == rows
    queries = [s for s, p in conn.calls if "GROUP BY m.jurisdiction_id" in s and p == ("AL",)]
    assert ["topic_place_meeting" in sql for sql in queries] == [True, False, True, False]


def test_by_place_is_only_filled_for_a_state(get) -> None:
    conn = _Conn(totals=[_totals()], by_place=[_place("j1", speakers_for=2)])
    assert get(conn).json()["by_place"] == []
    assert not any("GROUP BY m.jurisdiction_id" in s for s, _ in conn.calls)


def test_by_place_serves_analysed_counts_bound_to_the_state(get) -> None:
    rows = [_place("j1", speakers_against=6, speakers_question=1, meetings=2), _place("j2", speakers_for=9)]
    conn = _Conn(
        totals=[_totals()],
        by_state=[_state("AL", speakers_against=6, speakers_for=9, speakers_question=1, meetings=3)],
        by_place=rows,
        caption_by_place=[_place("j3", speakers_for=50)],
    )
    resp = get(conn, {"state": "Alabama"})
    assert resp.status_code == 200, resp.text
    assert resp.json()["by_place"] == rows
    place_calls = [(s, p) for s, p in conn.calls if "GROUP BY m.jurisdiction_id" in s]
    assert place_calls and all(p == ("AL",) for _, p in place_calls)


def test_by_place_adds_up_to_by_state() -> None:
    """Done-when (#2400): the places' sums equal the state's by_state counts, on either path."""
    state_rows = [_state("AL", speakers_against=6, speakers_for=9, meetings=4)]
    place_rows = [_place("j1", speakers_against=4, speakers_for=1), _place("j2", speakers_against=2, speakers_for=8)]
    places = data_centers.pick_position_places("AL", state_rows, place_rows, [])
    (st,), _src = data_centers.merge_caption_speakers_by_state(data_centers.merge_lean_by_state(state_rows, {}), [])
    for k in ("speakers_for", "speakers_against", "speakers_question", "speakers_neutral"):
        assert sum(getattr(p, k) for p in places) == getattr(st, k)
    # Caption path: no analysed speaker in the state, so both levels take caption shape.
    state_rows = [_state("AL", meetings=3)]
    cap_state = [{"state_code": "AL", "speakers_for": 9, "speakers_against": 6, "meetings": 3}]
    cap_place = [_place("j1", speakers_against=6, speakers_for=2), _place("j2", speakers_for=7)]
    places = data_centers.pick_position_places("AL", state_rows, [_place("j1")], cap_place)
    (st,), src = data_centers.merge_caption_speakers_by_state(
        data_centers.merge_lean_by_state(state_rows, {}), cap_state
    )
    assert src == "caption_shape"
    assert sum(p.speakers_for for p in places) == st.speakers_for == 9
    assert sum(p.speakers_against for p in places) == st.speakers_against == 6


def test_by_place_takes_caption_shape_only_when_the_state_has_no_analysed_speaker() -> None:
    cap = [_place("j9", speakers_for=3)]
    analysed = [_place("j1", speakers_neutral=1)]
    # The state has an analysed (neutral) speaker: keep analysis, as merge_caption_speakers_by_state does.
    got = data_centers.pick_position_places("AL", [_state("AL", speakers_neutral=1)], analysed, cap)
    assert [p.jurisdiction_id for p in got] == ["j1"]
    # Another state's speakers don't count for this one.
    got = data_centers.pick_position_places("AL", [_state("TX", speakers_for=5)], analysed, cap)
    assert [p.jurisdiction_id for p in got] == ["j9"]
    # Caption rows with no side don't replace the analysed rows.
    got = data_centers.pick_position_places("AL", [], analysed, [_place("j9")])
    assert [p.jurisdiction_id for p in got] == ["j1"]


def test_by_place_drops_rows_without_a_government() -> None:
    got = data_centers.pick_position_places("AL", [], [_place("", speakers_for=1), _place("j1", speakers_for=1)], [])
    assert [p.jurisdiction_id for p in got] == ["j1"]


def test_by_place_falls_back_to_caption_shape_over_http(get) -> None:
    conn = _Conn(
        totals=[_totals(speakers_for=0, speakers_against=0, speakers_question=0, speakers_neutral=0)],
        by_state=[_state("AL", meetings=2)],
        caption_by_state=[{"state_code": "AL", "speakers_for": 9, "speakers_against": 6, "meetings": 2}],
        caption_by_place=[_place("j1", speakers_for=9, speakers_against=6, meetings=2)],
    )
    body = get(conn, {"state": "AL"}).json()
    assert body["by_place"] == [_place("j1", speakers_for=9, speakers_against=6, meetings=2)]
    (al,) = [s for s in body["by_state"] if s["state_code"] == "AL"]
    assert (al["speakers_for"], al["speakers_against"]) == (9, 6)


class _NoPlaceConn(_Conn):
    """A serving copy where the by_place match fails (say, a jurisdictions column is missing)."""

    async def fetch(self, sql: str, *params: Any):
        if "GROUP BY m.jurisdiction_id" in sql:
            self.calls.append((sql, params))
            raise asyncpg.exceptions.UndefinedColumnError("column j.population does not exist")
        return await super().fetch(sql, *params)


def test_by_place_failure_never_fails_the_totals(get) -> None:
    resp = get(_NoPlaceConn(totals=[_totals()]), {"state": "AL"})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["available"] is True and body["by_place"] == []
    assert body["totals"]["speakers_against"] == 4


def test_approved_hide_and_remove_apply_to_served_quotes(get, monkeypatch) -> None:
    """#1064: an approved hide shows "A resident"; an approved remove drops the quote."""
    from api.routes import speaker_claims

    seen: list[list[str]] = []

    def actions(ids, *_a, **_k):
        seen.append(sorted(ids))
        return {"c-against": "hide", "c-for": "remove"}

    monkeypatch.setattr(speaker_claims, "approved_hide_remove", actions)
    conn = _Conn(
        totals=[_totals()],
        quotes=[
            _quote("against", speaker_display_name="Audra T."),
            _quote("for", speaker_display_name="Ben K."),
            _quote("question", speaker_display_name="Cal M."),
        ],
    )
    body = get(conn, {"state": "AL"}).json()
    assert seen == [["c-against", "c-for", "c-question"]]
    assert [q["speaker_display_name"] for q in body["quotes"]["against"]] == ["A resident"]
    assert body["quotes"]["for"] == []
    assert [q["speaker_display_name"] for q in body["quotes"]["question"]] == ["Cal M."]
