"""GET /api/topics/{topic}/caption-facts (#1125): the real counts behind a topic caption.

The DB layer is mocked: ``get_db_pool`` returns a fake pool that routes each SQL to canned rows. The rows are test
stand-ins for the shapes the marts return, not warehouse figures.
"""

from __future__ import annotations

import asyncio
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import topic_caption_facts as tcf

PATH = "/api/topics/{}/caption-facts"


class _Conn:
    def __init__(self, routes: dict[str, Any], fail: tuple[str, ...] = ()):
        self.routes = routes
        self.fail = fail
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        for marker in self.fail:
            if marker in sql:
                raise asyncpg.exceptions.UndefinedTableError(f'relation "{marker}" does not exist')
        for marker, rows in self.routes.items():
            if marker in sql:
                return rows(params) if callable(rows) else rows
        return []

    async def fetchval(self, sql: str, *params: Any):
        rows = await self.fetch(sql, *params)
        return next(iter(rows[0].values())) if rows else None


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
    def _get(conn: _Conn, topic: str, params: dict[str, Any] | None = None) -> httpx.Response:
        async def pool():
            return _Pool(conn)

        monkeypatch.setattr(tcf, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(tcf.router)

        async def go():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.get(PATH.format(topic), params=params or {})

        return asyncio.run(go())

    return _get


POPS = [
    {"state_code": "CA", "state": "California", "population": 39_000_000},
    {"state_code": "NC", "state": "North Carolina", "population": 10_000_000},
    {"state_code": "FL", "state": "Florida", "population": 21_000_000},
]
TOPIC_STATES = [
    {"state_code": "CA", "state": None, "meetings": 570},
    {"state_code": "NC", "state": None, "meetings": 317},
    {"state_code": "FL", "state": None, "meetings": 40},
]


def topic_conn(**extra) -> _Conn:
    routes = {
        # #2960: states and the nation count as the map does (topic_meeting_year), so the headline and the map agree.
        "sum(m.meetings)::int AS meetings": TOPIC_STATES,
        "FROM civicsearch_topic": [{"topic_id": 100003, "query_id": "short-term-rentals"}],
        "FROM browse_transcript_count": [{"n": 4186}],
        "FROM browse_entity_state_transcript_count": TOPIC_STATES,
        "FROM browse_entity_place_transcript_count": [
            {"name": "Orlando", "meetings": 13},
            {"name": "Orlando Utilities", "meetings": 20},
            {"name": "Titusville", "meetings": 9},
        ],
        "FROM jurisdictions": POPS,
    }
    # A test's own routes are matched first (a marker can sit inside another query, e.g. topic_meeting_year's state name).
    mine = extra.pop("routes", {})
    return _Conn({**mine, **{k: v for k, v in routes.items() if k not in mine}}, **extra)


def test_national_topic_counts_and_ratio(get):
    conn = topic_conn(fail=("topic_meeting_lean",))
    r = get(conn, "short-term-rentals")
    assert r.status_code == 200
    d = r.json()
    assert d["topic"] == "short-term-rentals"
    assert d["scope"]["level"] == "national"
    # The nation is the states' sum (the map's count), not the browse mart's 4186 (#2960).
    assert d["meetings"] == 570 + 317 + 40
    assert [s["state_code"] for s in d["states"]] == ["CA", "NC", "FL"]
    assert d["states"][0]["state"] == "California"
    assert d["states"][0]["population"] == 39_000_000
    assert d["top_state"] == "CA"
    assert d["ratio_to_next"] == pytest.approx(1.8, abs=0.01)
    # Not data centers: no speakers; topic_meeting_lean missing -> every AI reading is null, not 0.
    assert d["speakers"] is None
    assert d["public_against_meetings"] is None and d["disagreement_meetings"] is None
    assert any("topic_meeting_lean" in sql for sql, _ in conn.calls)


def test_state_scope_reads_the_state_from_the_national_list(get):
    r = get(topic_conn(), "short-term-rentals", {"state": "fl"})
    d = r.json()
    assert d["scope"] == {"level": "state", "state_code": "FL", "state": "Florida", "city": None, "county_geoid": None, "county": None}
    assert d["meetings"] == 40
    # The state list is never narrowed: the state can be ranked.
    assert len(d["states"]) == 3


def test_city_scope_prefers_the_exact_place(get):
    r = get(topic_conn(), "short-term-rentals", {"state": "FL", "city": "orlando"})
    d = r.json()
    assert d["scope"]["level"] == "city"
    assert d["place"] == "Orlando"
    assert d["meetings"] == 13
    assert [p["name"] for p in d["places"]] == ["Orlando", "Orlando Utilities", "Titusville"]


def test_city_without_state_is_ignored(get):
    d = get(topic_conn(), "short-term-rentals", {"city": "Orlando"}).json()
    assert d["scope"]["level"] == "national"
    assert d["places"] is None


def test_topic_meeting_lean_lights_up_when_present(get):
    lean = [{"lean_meetings": 80, "public_against_meetings": 30, "public_for_meetings": 5,              "disagreement_meetings": 12, "disagreement_states": 4}]
    conn = topic_conn(routes={"FROM topic_meeting_lean": lean})
    d = get(conn, "short-term-rentals").json()
    assert d["lean_meetings"] == 80
    assert d["public_for_meetings"] == 5
    assert d["disagreement_meetings"] == 12
    # #1200: no split or silent count in this row: 0, not derived.
    assert d["public_silent_meetings"] == 0
    assert d["public_split_meetings"] == 0
    params = next(p for s, p in conn.calls if "topic_meeting_lean" in s)
    assert params[0] == 100003


def test_alias_resolves_flock_to_the_plate_reader_topic(get):
    conn = topic_conn()
    get(conn, "flock")
    sql, params = conn.calls[0]
    assert "civicsearch_topic" in sql and params == ("license-plate-readers",)


def test_unknown_topic_is_404(get):
    conn = _Conn({"FROM civicsearch_topic": []})
    assert get(conn, "nope").status_code == 404


def test_required_query_failure_is_503(get):
    conn = topic_conn(fail=("FROM civicsearch_topic",))
    assert get(conn, "short-term-rentals").status_code == 503


def test_curated_topic_sends_its_phrases(get):
    """#1776: a curated topic's phrases come with the counts (JSONB arrives as text), so the caption can say what counts."""
    topic = [{"topic_id": 100010, "query_id": "traffic-safety", "keyword_stats": '["traffic safety", "speed limit"]', "source": "curated"}]
    d = get(topic_conn(routes={"FROM civicsearch_topic": topic}), "traffic-safety").json()
    assert d["phrases"] == ["traffic safety", "speed limit"]


def test_phrases_null_for_non_curated_and_data_centers(get):
    theme = [{"topic_id": 7, "query_id": "budget", "keyword_stats": '["budget hearing"]', "source": "civicsearch"}]
    assert get(topic_conn(routes={"FROM civicsearch_topic": theme}), "budget").json()["phrases"] is None
    # An older row without the columns, and a curated topic with no phrases, send null, never [].
    assert get(topic_conn(), "short-term-rentals").json()["phrases"] is None
    empty = [{"topic_id": 100003, "query_id": "short-term-rentals", "keyword_stats": "[]", "source": "curated"}]
    assert get(topic_conn(routes={"FROM civicsearch_topic": empty}), "short-term-rentals").json()["phrases"] is None
    dc = [{"topic_id": 100001, "query_id": "data-centers", "keyword_stats": '["data center"]', "source": "curated"}]
    assert get(dc_conn(routes={"FROM civicsearch_topic": dc}), "data-centers").json()["phrases"] is None


def dc_conn(**extra) -> _Conn:
    routes = {
        "FROM civicsearch_topic": [{"topic_id": 100001, "query_id": "data-centers"}],
        "count(DISTINCT m.video_id)::int AS n FROM data_center_meeting_mention": [{"n": 1859}],
        "GROUP BY m.state_code": [
            {"state_code": "NC", "state": "North Carolina", "meetings": 122},
            {"state_code": "GA", "state": "Georgia", "meetings": 118},
        ],
        "FROM data_center_meeting_position": [
            {"for_": 3, "against": 18, "question": 1, "neutral": 7, "meetings_reviewed": 188, "states": 4,
             "decisions_with_tally": 12, "votes_for": 79, "votes_against": 10}
        ],
        "FROM data_center_meeting_lean": [
            {"lean_meetings": 1828, "public_against_meetings": 283, "public_against_states": 32, "public_for_meetings": 0,
             "disagreement_meetings": 23, "disagreement_states": 10}
        ],
        "FROM jurisdictions": POPS,
    }
    routes.update(extra.pop("routes", {}))
    return _Conn(routes, **extra)


def test_data_centers_reads_speakers_and_lean(get):
    d = get(dc_conn(), "data-centers").json()
    assert d["meetings"] == 1859
    assert d["speakers"] == {"for": 3, "against": 18, "question": 1, "neutral": 7, "states": 4, "meetings_reviewed": 188}
    # #1289: the recorded votes, so the stance headline can be checked against them.
    assert d["votes"] == {"decisions": 12, "for": 79, "against": 10, "decisions_for": None, "decisions_against": None}
    assert d["public_against_meetings"] == 283
    assert d["public_against_states"] == 32
    assert d["public_for_meetings"] == 0  # #1200: read from public_lean for data centers too
    assert d["disagreement_meetings"] == 23
    assert d["disagreement_states"] == 10
    assert d["top_state"] == "NC"


def test_data_centers_missing_marts_are_null(get):
    conn = dc_conn(fail=("data_center_meeting_position", "data_center_meeting_lean", "jurisdictions"))
    d = get(conn, "data-centers", {"state": "GA"}).json()
    assert d["meetings"] == 118
    assert d["speakers"] is None
    assert d["votes"] is None
    assert d["lean_meetings"] is None and d["disagreement_meetings"] is None
    assert d["states"][0]["population"] is None


def test_data_centers_reviewed_no_votes(get):
    """#1289: meetings reviewed with no tally give 0 decisions (a real 0); votes stay 0, never null sums."""
    row = {"for_": 0, "against": 0, "question": 0, "neutral": 0, "meetings_reviewed": 24, "states": 0,
           "decisions_with_tally": 0, "votes_for": None, "votes_against": None}
    d = get(dc_conn(routes={"FROM data_center_meeting_position": [row]}), "data-centers", {"state": "AL"}).json()
    assert d["speakers"]["meetings_reviewed"] == 24
    assert d["votes"] == {"decisions": 0, "for": 0, "against": 0, "decisions_for": 0, "decisions_against": 0}


def test_lean_sql_scopes():
    sql, params = tcf.build_lean_sql(100001, "GA", "fayette")
    assert "data_center_meeting_lean" in sql and "topic_id" not in sql
    assert params == ["GA", "fayette"]
    sql, params = tcf.build_lean_sql(100005, None, None)
    assert "topic_meeting_lean" in sql and params == [100005]


def test_lean_sql_leaves_keyword_false_hits_out():
    """#1717: a meeting the reading flagged ``excluded_no_item`` (no item on the topic) is not a meeting read and has no
    position, for data centers and every other topic, at every scope."""
    for args in ((tcf.DATA_CENTERS_TOPIC_ID, None, None), (tcf.DATA_CENTERS_TOPIC_ID, "AL", "tuscaloosa"),
                 (100005, None, None), (100005, "GA", None)):
        sql, _ = tcf.build_lean_sql(*args)
        where = sql.split(" WHERE ", 1)[1]
        assert tcf.LEAN_COUNTED_SQL in where
    assert tcf.LEAN_COUNTED_SQL == "NOT coalesce(l.excluded_no_item, false)"


def _lean_by_scope(params):
    """Data-center lean rows that depend on the scope params: (state, city) -> canned counts (test stand-ins)."""
    if not params:
        return [{"lean_meetings": 1828, "public_against_meetings": 283, "public_against_states": 32,
                 "disagreement_meetings": 23, "disagreement_states": 10}]
    if len(params) == 1:
        return [{"lean_meetings": 71, "public_against_meetings": 6, "public_against_states": 1,
                 "disagreement_meetings": 0, "disagreement_states": 0}]
    return [{"lean_meetings": 2, "public_against_meetings": 0, "public_against_states": 0,
             "disagreement_meetings": 0, "disagreement_states": 0}]


def test_city_scope_returns_state_then_national_readings(get):
    """#1182: a city too thin for its own reading gets its state's and the country's, nearest first."""
    conn = dc_conn(routes={
        "FROM data_center_meeting_lean": _lean_by_scope,
        "GROUP BY m.jurisdiction_name": [{"name": "Tuscaloosa", "meetings": 2}],
        "count(DISTINCT m.video_id)::int AS n": [{"n": 2}],
        "FROM jurisdictions": [{"state_code": "AL", "state": "Alabama", "population": 5_000_000}],
    })
    d = get(conn, "data-centers", {"state": "AL", "city": "Tuscaloosa"}).json()
    assert d["public_against_meetings"] == 0
    assert [(w["level"], w["state_code"], w["state"]) for w in d["wider"]] == [
        ("state", "AL", "Alabama"),
        ("national", None, None),
    ]
    assert d["wider"][0]["public_against_meetings"] == 6
    assert d["wider"][1]["public_against_meetings"] == 283
    assert d["wider"][1]["public_against_states"] == 32


def test_state_scope_returns_national_reading_and_national_none(get):
    conn = dc_conn(routes={"FROM data_center_meeting_lean": _lean_by_scope})
    d = get(conn, "data-centers", {"state": "GA"}).json()
    assert [w["level"] for w in d["wider"]] == ["national"]
    assert get(dc_conn(), "data-centers").json()["wider"] is None


def test_wider_left_out_when_no_reading_loaded(get):
    conn = topic_conn(fail=("topic_meeting_lean",))
    d = get(conn, "short-term-rentals", {"state": "FL"}).json()
    assert d["wider"] == []


def test_split_and_silent_add_up_to_the_meetings_read(get):
    """#1200: the four positions (against, for, split, silent) always add up to the meetings read."""
    lean = [{"lean_meetings": 100, "public_against_meetings": 20, "public_for_meetings": 10, "public_silent_meetings": 60,
             "public_split_meetings": 10,
             "disagreement_meetings": 0, "disagreement_states": 0}]
    d = get(topic_conn(routes={"FROM topic_meeting_lean": lean}), "guns").json()
    assert (d["public_against_meetings"], d["public_for_meetings"], d["public_split_meetings"], d["public_silent_meetings"]) == (20, 10, 10, 60)


def test_lean_sql_reads_for_and_silent_from_public_lean():
    sql, _ = tcf.build_lean_sql(100005, None, None)
    assert "AS public_for_meetings" in sql and "AS public_silent_meetings" in sql
    assert "did_not_speak" in sql and "no_public_comment_on_data_center" in sql
    assert "public_lean_p, 0) >= 0.7" in sql


def test_split_counts_mixed_and_unsure_leans_only():
    """A label outside the question's choices (#1201) is never counted as split."""
    sql, _ = tcf.build_lean_sql(100002, None, None)
    assert "l.public_lean = 'mixed'" in sql and "public_lean_p, 0) < 0.7" in sql


def test_nothing_read_is_zero_and_a_failed_read_is_null(get):
    """#1200: a lean query that ran and found nothing is 0 ("no reading yet"); one that failed stays null."""
    empty = [{"lean_meetings": 0, "public_against_meetings": 0, "public_against_states": 0, "public_for_meetings": 0,
              "public_silent_meetings": 0, "public_split_meetings": 0, "disagreement_meetings": 0, "disagreement_states": 0}]
    d = get(topic_conn(routes={"FROM topic_meeting_lean": empty}), "guns").json()
    assert d["lean_meetings"] == 0 and d["public_against_meetings"] is None
    d = get(topic_conn(fail=("topic_meeting_lean",)), "guns").json()
    assert d["lean_meetings"] is None


# --- #1290: which way the votes went, and the caption comments --------------------------------------------------------

def test_vote_sides_and_caption_comments(get):
    routes = {
        "FROM data_center_decision": [
            {"decisions_tallied": 12, "yes_votes": 79, "no_votes": 10, "decisions_for": 7, "decisions_against": 5, "has_side": True}
        ],
        # #2980: both sources in one query (YouTube captions + Open Publica), matched before the YouTube-only one.
        "FROM data_center_openpublica_comment": [{"comments": 6016, "governments": 576, "youtube": 2993, "openpublica": 3023}],
        "FROM data_center_comment": [{"comments": 2822, "governments": 334, "youtube": 2822}],
    }
    d = get(dc_conn(routes=routes), "data-centers").json()
    assert d["votes"]["decisions_for"] == 7 and d["votes"]["decisions_against"] == 5
    assert d["caption_comments"] == {"comments": 6016, "governments": 576, "youtube": 2993, "openpublica": 3023}


def test_caption_comments_fall_back_to_youtube_where_open_publica_is_absent(get):
    """#2980: Open Publica's table is local only; elsewhere the count is YouTube's alone and openpublica is null."""
    routes = {"FROM data_center_comment": [{"comments": 2822, "governments": 334, "youtube": 2822}]}
    d = get(dc_conn(routes=routes, fail=("data_center_openpublica_comment",)), "data-centers").json()
    assert d["caption_comments"] == {"comments": 2822, "governments": 334, "youtube": 2822, "openpublica": None}


def test_with_sides_every_vote_count_comes_from_the_decision_mart(get):
    routes = {
        "FROM data_center_decision": [
            {"decisions_tallied": 4, "yes_votes": 20, "no_votes": 3, "decisions_for": 3, "decisions_against": 1, "has_side": True}
        ]
    }
    v = get(dc_conn(routes=routes), "data-centers").json()["votes"]
    # The positions mart said 12 decisions; the decision mart (preferred analysis, no ties) has 4: one basis, one count.
    assert v == {"decisions": 4, "for": 20, "against": 3, "decisions_for": 3, "decisions_against": 1}


def test_vote_sides_and_comments_scope_like_the_speakers(get):
    conn = dc_conn(routes={"FROM data_center_decision": [{"decisions_tallied": 1, "decisions_for": 1, "decisions_against": 0, "has_side": True}]})
    get(conn, "data-centers", {"state": "AL", "city": "Tuscaloosa"})
    for marker in ("FROM data_center_decision", "FROM data_center_comment"):
        assert next(p for sql, p in conn.calls if marker in sql) == ("AL", "tuscaloosa")


def test_missing_vote_side_or_comment_table_is_null_not_zero(get):
    d = get(dc_conn(fail=("data_center_decision", "data_center_comment")), "data-centers").json()
    assert d["votes"]["decisions"] == 12  # the tallies still come from the positions mart
    assert d["votes"]["decisions_for"] is None and d["votes"]["decisions_against"] is None
    assert d["caption_comments"] is None


def test_serving_copy_without_vote_side_has_null_sides(get):
    d = get(dc_conn(routes={"FROM data_center_decision": [{"decisions_for": 0, "decisions_against": 0, "has_side": False}]}), "data-centers").json()
    assert d["votes"]["decisions_for"] is None


def test_other_topics_have_no_caption_comments(get):
    conn = _Conn({"sum(m.meetings)::int AS meetings": [], "FROM browse_entity_state_transcript_count": [], "FROM civicsearch_topic": [{"topic_id": 100005, "query_id": "guns"}], "FROM jurisdictions": POPS})
    d = get(conn, "guns").json()
    assert d["caption_comments"] is None and d["votes"] is None


# --- #1330: officials' positions and meetings with any position --------------------------------------------------------

def test_official_positions_and_position_meetings(get):
    routes = {
        "FROM data_center_meeting_lean": [
            {"lean_meetings": 71, "public_against_meetings": 6, "public_against_states": 1, "public_for_meetings": 0,
             "public_split_meetings": 2, "public_silent_meetings": 63, "disagreement_meetings": 0, "disagreement_states": 0,
             "official_against_meetings": 7, "official_for_meetings": 8, "official_divided_meetings": 13,
             "position_meetings": 31, "both_position_meetings": 5}
        ]
    }
    d = get(dc_conn(routes=routes), "data-centers", {"state": "AL"}).json()
    assert (d["official_against_meetings"], d["official_for_meetings"], d["official_divided_meetings"]) == (7, 8, 13)
    assert d["position_meetings"] == 31 and d["both_position_meetings"] == 5


def test_lean_sql_counts_official_positions_on_the_p07_rule():
    sql, _ = tcf.build_lean_sql(tcf.DATA_CENTERS_TOPIC_ID, "AL", None)
    assert "official_lean = 'mostly_opposed' AND coalesce(l.official_lean_p, 0) >= 0.7" in sql
    assert "AS position_meetings" in sql and "AS both_position_meetings" in sql


def test_older_reading_without_official_counts_leaves_them_null(get):
    d = get(dc_conn(), "data-centers").json()
    assert d["position_meetings"] is None and d["official_for_meetings"] is None


def test_classifier_speakers_are_a_labelled_separate_source(get):
    """#1391: speakers' own words read by the classifier come back as their own labelled block, scoped like the rest,
    and never fold into the hand-counted speakers."""
    clf = [{"for_": 4, "against": 9, "concerns_only": 3, "no_position": 1, "meetings": 6}]
    conn = topic_conn(routes={"FROM meeting_speaker_topic_side": clf})
    d = get(conn, "guns", {"state": "GA", "city": "Atlanta"}).json()
    c = d["classifier_speakers"]
    assert c == {"source": "speakers' own words, classifier", "for": 4, "against": 9, "concerns_only": 3,
                 "no_position": 1, "meetings": 6}
    assert d["speakers"] is None
    sql, params = next((s, p) for s, p in conn.calls if "meeting_speaker_topic_side" in s)
    assert "not_sure" in sql and params == (100003, "GA", "atlanta")  # topic_conn resolves every slug to 100003


def test_classifier_speakers_null_when_missing_or_none_read(get):
    assert get(topic_conn(fail=("meeting_speaker_topic_side",)), "guns").json()["classifier_speakers"] is None
    zero = [{"for_": 0, "against": 0, "concerns_only": 0, "no_position": 0, "meetings": 0}]
    assert get(topic_conn(routes={"FROM meeting_speaker_topic_side": zero}), "guns").json()["classifier_speakers"] is None


def test_wider_items_carry_each_scopes_recorded_votes(get):
    """#1807: a broader scope's item carries that scope's own votes (same query as the top-level votes), so a town shown
    its state's title can run the same check against the record."""

    def position(params):
        state, city = params
        if state is None:
            return [{"for_": 9, "against": 40, "question": 0, "neutral": 0, "meetings_reviewed": 500, "states": 30,
                     "decisions_with_tally": 200, "votes_for": 900, "votes_against": 300}]
        if city is None:
            return [{"for_": 2, "against": 5, "question": 0, "neutral": 0, "meetings_reviewed": 40, "states": 1,
                     "decisions_with_tally": 9, "votes_for": 50, "votes_against": 20}]
        return [{"for_": 0, "against": 0, "question": 0, "neutral": 0, "meetings_reviewed": 1, "states": 1,
                 "decisions_with_tally": 0, "votes_for": None, "votes_against": None}]

    def sides(params):
        state, city = params
        if state is None:
            return [{"decisions_tallied": 200, "yes_votes": 900, "no_votes": 300, "decisions_for": 150,
                     "decisions_against": 50, "has_side": True}]
        if city is None:
            return [{"decisions_tallied": 9, "yes_votes": 50, "no_votes": 20, "decisions_for": 4,
                     "decisions_against": 5, "has_side": True}]
        return [{"decisions_tallied": 0, "yes_votes": None, "no_votes": None, "decisions_for": 0,
                 "decisions_against": 0, "has_side": True}]

    conn = dc_conn(routes={
        "FROM data_center_meeting_lean": _lean_by_scope,
        "FROM data_center_meeting_position": position,
        "FROM data_center_decision": sides,
        "GROUP BY m.jurisdiction_name": [{"name": "Tuscaloosa", "meetings": 2}],
        "count(DISTINCT m.video_id)::int AS n": [{"n": 2}],
    })
    d = get(conn, "data-centers", {"state": "AL", "city": "Tuscaloosa"}).json()
    state_w, national_w = d["wider"]
    assert state_w["votes"] == {"decisions": 9, "for": 50, "against": 20, "decisions_for": 4, "decisions_against": 5}
    assert national_w["votes"] == {"decisions": 200, "for": 900, "against": 300, "decisions_for": 150,
                                   "decisions_against": 50}
    # The place's own votes are unchanged.
    assert d["votes"]["decisions"] == 0


def test_wider_votes_null_for_topics_without_recorded_votes(get):
    conn = topic_conn(routes={"FROM topic_meeting_lean": [
        {"lean_meetings": 10, "public_against_meetings": 1, "public_against_states": 1, "disagreement_meetings": 0,
         "disagreement_states": 0}]})
    d = get(conn, "short-term-rentals", {"state": "FL"}).json()
    assert d["wider"] and all(w["votes"] is None for w in d["wider"])


def test_the_nation_counts_only_meetings_in_a_state() -> None:
    """#1772: a meeting with no state (a Canadian council, a CBC newscast) is on no state's map, so the nation's
    counts leave it out too and equal the states' sum."""
    for topic_id in (tcf.DATA_CENTERS_TOPIC_ID, 100005):
        sql, _ = tcf.build_lean_sql(topic_id, None, None)
        assert "l.state_code IS NOT NULL" in sql


# --- caption counts from the v4 readings (#2016) ------------------------------------------------------------------

from api.topic_readings import TopicSide  # noqa: E402

P1 = "homelessness-and-shelters.p1-continue-existing"
P2 = "homelessness-and-shelters.p2-add-new-capacity"


def test_v4_lean_sql_has_the_v1_columns_and_the_side():
    cols = ("lean_meetings", "public_against_meetings", "public_against_states", "public_for_meetings",
            "public_silent_meetings", "public_split_meetings", "disagreement_meetings", "disagreement_states",
            "official_against_meetings", "official_for_meetings", "official_divided_meetings", "position_meetings",
            "both_position_meetings")
    v1, _ = tcf.build_lean_sql(100018, "AL", None)
    for side, col in (("public", "s.pub"), ("council", "s.cou"), ("all", "s.stance")):
        sql, params = tcf.build_v4_lean_sql(100018, "AL", None, TopicSide(side), P1)
        assert all(f"AS {c}" in sql and f"AS {c}" in v1 for c in cols)
        assert f"FILTER (WHERE {col} = 'for')" in sql
        assert "r.proposition_slug = $2" in sql
        assert params == [100018, P1, "AL"]
    # City scope adds a name filter on the meeting's jurisdiction.
    _, p = tcf.build_v4_lean_sql(100018, "AL", "mobile", TopicSide.public, P1)
    assert p == [100018, P1, "AL", "mobile"]


def v4_conn(lean_row: dict[str, Any]) -> _Conn:
    return topic_conn(routes={
        "SELECT DISTINCT proposition_slug": [{"proposition_slug": P2}, {"proposition_slug": P1}],
        "AS lean_meetings": [lean_row],
        # #2592: a v4 topic counts its meetings as its map does (topic_meeting_year).
        "FROM topic_meeting_year": [{"state_code": "CA", "state": "California", "meetings": 40}],
    })


LEAN_ROW = {
    "lean_meetings": 148, "public_against_meetings": 1, "public_against_states": 1, "public_for_meetings": 2,
    "public_silent_meetings": 145, "public_split_meetings": 0, "disagreement_meetings": 0, "disagreement_states": 0,
    "official_against_meetings": 0, "official_for_meetings": 0, "official_divided_meetings": 0,
    "position_meetings": 3, "both_position_meetings": 0,
}


def test_v4_topic_caption_reads_the_proposition_counts(get):
    conn = v4_conn(LEAN_ROW)
    d = get(conn, "short-term-rentals", {"state": "CA", "side": "council", "proposition": P2}).json()
    assert d["reading"] == "v4" and d["side"] == "council" and d["proposition"] == P2
    assert d["lean_meetings"] == 148 and d["public_for_meetings"] == 2 and d["public_silent_meetings"] == 145
    sql, params = next(c for c in conn.calls if "AS lean_meetings" in c[0] and "v4_stance" in c[0])
    assert params[:2] == (100003, P2) and "FROM topic_meeting_lean" not in sql
    # The wider (national) scope reads the same proposition and side.
    assert d["wider"][0]["level"] == "national"


def test_v4_topic_caption_defaults_to_all_questions_and_rejects_a_foreign_slug(get):
    # #2592: the stand-in topic's questions all have a colour direction, so it opens on All questions.
    d = get(v4_conn(LEAN_ROW), "short-term-rentals").json()
    assert d["proposition"] == "all" and d["side"] == "public"
    assert d["meetings"] == 40  # the map's count: the states' sum, the number the map title shows
    assert get(v4_conn(LEAN_ROW), "short-term-rentals", {"proposition": "bike-lanes.p1-add-lane"}).status_code == 422


def test_v1_topic_caption_is_unchanged(get):
    d = get(topic_conn(fail=("topic_meeting_lean",)), "short-term-rentals").json()
    assert d["reading"] == "v1" and d["proposition"] is None


# --- #2077: data centers read the v4 readings, as the maps do ---------------------------------------------------------

DC_P1 = "data-centers.p1-approve-project"
DC_P2 = "data-centers.p2-siting"


def dc_v4_conn(**extra) -> _Conn:
    """Stand-in rows: the map's counts (topic_meeting_year) are the narrower set, the v1 mention marts the wider one."""
    routes = {
        "FROM topic_meeting_year": [
            {"state_code": "VA", "state": "Virginia", "meetings": 46},
            {"state_code": "GA", "state": "Georgia", "meetings": 30},
        ],
        "SELECT DISTINCT proposition_slug": [{"proposition_slug": DC_P2}, {"proposition_slug": DC_P1}],
        "AS lean_meetings": [LEAN_ROW],
    }
    routes.update(extra.pop("routes", {}))
    base = dc_conn(routes=routes, **extra)
    # The v4 routes must win over dc_conn's looser markers ("GROUP BY m.state_code" is in both state queries).
    base.routes = {**routes, **{k: v for k, v in base.routes.items() if k not in routes}}
    return base


def test_data_centers_meetings_are_the_maps_count(get):
    """Our numbers match (AGENTS.md, #5103): never the wider mention count, which #4750 used when it was larger."""
    d = get(dc_v4_conn(), "data-centers").json()
    assert d["reading"] == "v4" and d["proposition"] == "all" and d["side"] == "public"  # #2592 default
    assert d["meetings"] == 46 + 30 == sum(s["meetings"] for s in d["states"])
    assert d["v1_basis"]["meetings"] == 1859
    assert d["v1_basis"]["covers"] == ["speakers", "votes", "caption_comments", "classifier_speakers"]
    assert [s["state_code"] for s in d["states"]] == ["VA", "GA"]
    assert d["lean_meetings"] == 148


def test_data_centers_state_scope_is_the_maps_count(get):
    d = get(dc_v4_conn(), "data-centers", {"state": "va"}).json()
    assert d["meetings"] == 46 and d["scope"]["level"] == "state"


#: Test stand-ins for the map's rows (/api/topics/{id}/places): a county government, a city in it, a city elsewhere and a
#: school district, which belongs to no county.
MAP_ROWS = [
    {"jurisdiction_name": "Loudoun County", "jurisdiction_type": "county", "geoid": "51107", "meetings": 12},
    {"jurisdiction_name": "Leesburg", "jurisdiction_type": "town", "geoid": "5144984", "meetings": 5},
    {"jurisdiction_name": "Richmond", "jurisdiction_type": "city", "geoid": "5167000", "meetings": 9},
    {"jurisdiction_name": "Loudoun County Public Schools", "jurisdiction_type": "school_district", "geoid": "5102250", "meetings": 3},
    {"jurisdiction_name": "Ashburn", "jurisdiction_type": "city", "geoid": "5103000", "meetings": 0},
]


@pytest.mark.parametrize("topic", ["data-centers", "short-term-rentals"])
def test_a_city_or_county_counts_what_the_map_counts(get, monkeypatch, topic):
    """#5103: Tuscaloosa read 44 meetings in the caption and 47 on the map; its county read 0 and 53."""

    async def places(conn, topic_id, state_code):
        return 29, MAP_ROWS

    async def county_of(conn, state_code):
        return {"5144984": "51107", "5167000": "51760"}

    monkeypatch.setattr(tcf, "_fetch_topic_places", places)
    monkeypatch.setattr(tcf, "fetch_county_of", county_of)

    def conn() -> _Conn:
        c = dc_v4_conn() if topic == "data-centers" else v4_conn(LEAN_ROW)
        c.routes = {tcf.COUNTY_NAME_SQL: [{"county": "Loudoun County"}], **c.routes}
        c.fail = ("FROM jurisdiction_county ",)  # a copy without that table still answers (it was a 503)
        return c

    city = get(conn(), topic, {"state": "VA", "city": "Leesburg"}).json()
    county = get(conn(), topic, {"state": "VA", "county_geoid": "51107"}).json()
    assert city["meetings"] == 5 and city["place"] == "Leesburg"
    assert county["place"] == "Loudoun County"
    assert county["meetings"] == 12 + 5 and county["scope"]["level"] == "county"
    # The list behind the count is a whole state's, so neither offers it.
    assert city["meetings_listed"] is False and county["meetings_listed"] is False


def test_data_centers_honour_side_and_proposition(get):
    conn = dc_v4_conn()
    d = get(conn, "data-centers", {"state": "VA", "side": "council", "proposition": DC_P2}).json()
    assert d["side"] == "council" and d["proposition"] == DC_P2
    sql, params = next(c for c in conn.calls if "AS lean_meetings" in c[0] and "v4_stance" in c[0])
    assert params[:2] == (100001, DC_P2) and "data_center_meeting_lean" not in sql
    assert d["wider"][0]["level"] == "national"
    assert get(dc_v4_conn(), "data-centers", {"proposition": "bike-lanes.p1-add-lane"}).status_code == 422


def test_data_centers_without_v4_readings_keep_the_v1_count_and_lean(get):
    d = get(dc_conn(), "data-centers").json()
    assert d["reading"] == "v1" and d["v1_basis"] is None and d["meetings"] == 1859


# --- #2464: this year and last per state, for the "rising fastest" headline --------------------------------------------

def test_states_carry_this_year_and_last_year_counts(get):
    from datetime import UTC, datetime

    year_rows = [
        # Test stand-ins. CA: both years on record. NC: recorded both years, no topic meeting last year (a real 0).
        {"state_code": "CA", "meetings_this_year": 120, "meetings_last_year": 40,
         "recorded_this_year": 4000, "recorded_last_year": 3000},
        {"state_code": "NC", "meetings_this_year": 30, "meetings_last_year": None,
         "recorded_this_year": 900, "recorded_last_year": 800},
        # FL: no recorded meetings last year -> that year is not on record (null), never 0.
        {"state_code": "FL", "meetings_this_year": 10, "meetings_last_year": None,
         "recorded_this_year": 500, "recorded_last_year": None},
    ]
    conn = topic_conn(routes={"FROM recorded_meeting_year": year_rows})
    d = get(conn, "short-term-rentals").json()
    y = datetime.now(tz=UTC).year
    assert d["this_year"] == str(y) and d["last_year"] == str(y - 1)  # years on the wire as strings
    by = {s["state_code"]: s for s in d["states"]}
    assert (by["CA"]["meetings_this_year"], by["CA"]["meetings_last_year"]) == (120, 40)
    assert (by["CA"]["recorded_this_year"], by["CA"]["recorded_last_year"]) == (4000, 3000)
    assert by["NC"]["meetings_last_year"] == 0 and by["NC"]["recorded_last_year"] == 800
    assert by["FL"]["meetings_last_year"] is None and by["FL"]["recorded_last_year"] is None
    assert by["FL"]["meetings_this_year"] == 10
    sql, params = next((s, p) for s, p in conn.calls if "FROM recorded_meeting_year" in s)
    assert "FROM topic_meeting_year" in sql and params == (100003, y, y - 1)


def test_state_year_counts_null_when_the_read_fails(get):
    d = get(topic_conn(fail=("recorded_meeting_year",)), "short-term-rentals").json()
    assert d["this_year"] is None and d["last_year"] is None
    assert all(s["meetings_this_year"] is None and s["recorded_last_year"] is None for s in d["states"])
    assert d["meetings"] == 570 + 317 + 40  # the rest of the route is unaffected


def test_state_year_counts_drop_a_share_over_100_percent():
    out = tcf.state_year_counts([
        {"state_code": "TX", "meetings_this_year": 50, "meetings_last_year": 9,
         "recorded_this_year": 40, "recorded_last_year": 0},
    ])
    assert out["TX"] == {"meetings_this_year": None, "recorded_this_year": None,
                         "meetings_last_year": None, "recorded_last_year": None}
