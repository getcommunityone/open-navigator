"""GET /api/topics/{topic}/question-readings (#3077): the checked Claude reads per county or state, and the topic's
question list.

The DB layer is mocked; rows are test stand-ins shaped like the marts, not warehouse figures.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI, HTTPException

from api.routes import topic_question_readings as tqr


@pytest.fixture(autouse=True)
def _fresh_response_cache():
    """#3406: the routes reuse an answer for a minute; every test starts with an empty cache."""
    from api.ttl_cache import clear_ttl_cache

    clear_ttl_cache()
    yield
    clear_ttl_cache()


PATH = "/api/topics/{}/question-readings"
QUESTIONS = [
    {
        "proposition_slug": "data-centers.p1-moratorium",
        "label": "pause new data centers",
    },
    {
        "proposition_slug": "data-centers.p2-siting",
        "label": "allow a data center at the proposed location",
    },
    {
        "proposition_slug": "data-centers.p3-incentives",
        "label": "give a data center a tax break",
    },
]


class _Conn:
    def __init__(
        self,
        *,
        topic=None,
        questions=None,
        sided=None,
        areas=None,
        found=0,
        quotes=None,
        votes=None,
        divergence=None,
        divergence_quotes=None,
        openpublica=None,
        error=None,
        no_rule_votes=False,
        reasons=None,
        no_reasons_table=False,
        problem=None,
        no_problem_column=False,
        people=None,
        no_card_columns=False,
        no_decision_context_column=False,
        no_people_table=False,
        no_question_kind_column=False,
        no_person_org_columns=False,
    ):
        self.topic = (
            topic if topic is not None else {"topic_id": 7, "query_id": "data-centers"}
        )
        self.questions = QUESTIONS if questions is None else questions
        self.sided = sided or []
        self.areas = areas or []
        self.found = found
        self.quotes = quotes or []
        self.votes = votes or []
        self.divergence = divergence or []
        self.divergence_quotes = divergence_quotes or []
        self.openpublica = openpublica or []
        self.error = error
        self.no_rule_votes = no_rule_votes
        self.reasons = reasons or []
        self.no_reasons_table = no_reasons_table
        self.problem = problem
        self.no_problem_column = no_problem_column
        self.people = people or []
        self.no_card_columns = no_card_columns
        self.no_decision_context_column = no_decision_context_column
        self.no_people_table = no_people_table
        self.no_question_kind_column = no_question_kind_column
        self.no_person_org_columns = no_person_org_columns
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetchrow(self, sql: str, *params: Any):
        if self.error:
            raise self.error
        return self.topic or None

    async def fetchval(self, sql: str, *params: Any):
        if sql is tqr._PROBLEM_SQL:
            if self.no_problem_column:
                raise asyncpg.exceptions.UndefinedColumnError(
                    'column "problem_statement" does not exist'
                )
            return self.problem
        return self.found

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if sql is tqr._QUESTIONS_SQL:
            if self.no_question_kind_column:
                raise asyncpg.exceptions.UndefinedColumnError(
                    'column "question_kind" does not exist'
                )
            return self.questions
        if sql is tqr._QUESTIONS_SQL_LEGACY:
            return self.questions
        if sql is tqr._SIDED_SQL:
            return self.sided
        if sql is tqr._AREAS_SQL:
            return self.areas
        if sql is tqr._QUOTES_SQL:
            return self.quotes
        if sql is tqr._VOTES_SQL:
            if self.no_rule_votes:
                raise asyncpg.exceptions.UndefinedTableError(
                    'relation "meeting_vote" does not exist'
                )
            return self.votes
        if sql is tqr._VOTES_SQL_READ_ONLY:
            return self.votes
        if sql is tqr._OPENPUBLICA_VOTES_SQL:
            return self.openpublica
        if sql is tqr._DIVERGENCE_SQL:
            return self.divergence
        if sql is tqr._DIVERGENCE_QUOTES_SQL:
            return self.divergence_quotes
        if sql is tqr._REASONS_SQL:
            if self.no_reasons_table:
                raise asyncpg.exceptions.UndefinedTableError(
                    'relation "topic_place_reason" does not exist'
                )
            if self.no_decision_context_column or self.no_card_columns:
                raise asyncpg.exceptions.UndefinedColumnError(
                    "column p.decision_context does not exist"
                )
            return self.reasons
        if sql is tqr._REASONS_SQL_NO_CONTEXT:
            if self.no_card_columns:
                raise asyncpg.exceptions.UndefinedColumnError(
                    "column p.moral_evaluation does not exist"
                )
            return self.reasons
        if sql is tqr._REASONS_SQL_V1:
            return self.reasons
        if sql is tqr._REASON_PEOPLE_SQL:
            if self.no_people_table:
                raise asyncpg.exceptions.UndefinedTableError(
                    'relation "topic_place_reason_person" does not exist'
                )
            if self.no_person_org_columns:
                raise asyncpg.exceptions.UndefinedColumnError(
                    'column "person_id" does not exist'
                )
            return self.people
        if sql is tqr._REASON_PEOPLE_SQL_LEGACY:
            return self.people
        raise AssertionError(sql)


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
    def _get(conn: _Conn, topic: str = "data-centers", **params: Any) -> httpx.Response:
        # #3036: existing tests exercise the all-time topic_place_reading queries.
        params.setdefault("window", "all")
        async def pool():
            return _Pool(conn)

        monkeypatch.setattr(tqr, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(tqr.router, prefix="/api")

        async def go():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://t"
            ) as c:
                return await c.get(PATH.format(topic), params=params)

        return asyncio.run(go())

    return _get


def _area(area_id: str, **counts: Any) -> dict[str, Any]:
    row = {
        "area_id": area_id,
        "governments": ["Town A", None],
        "loaded_at": datetime(2026, 12, 10, 12, 0),
    }
    row.update(counts)
    return row


SLUGS = [q["proposition_slug"] for q in QUESTIONS]


def test_pick_question_prefers_the_most_divided_question() -> None:
    """#3346: a question 15-0 for is not divided; the default is the one where the public split."""
    sided = {"data-centers.p2-siting": 15, "data-centers.p1-moratorium": 6}
    divided = {"data-centers.p2-siting": 0, "data-centers.p1-moratorium": 3}
    assert tqr.pick_question(None, SLUGS, sided, divided) == (
        "data-centers.p1-moratorium",
        "most_divided",
    )
    # No division anywhere: fall back to the most sided question.
    assert tqr.pick_question(None, SLUGS, sided, {}) == (
        "data-centers.p2-siting",
        "most_sides",
    )
    # A tie on division goes to the more sided question.
    tie = {"data-centers.p2-siting": 2, "data-centers.p1-moratorium": 2}
    assert tqr.pick_question(None, SLUGS, sided, tie)[0] == "data-centers.p2-siting"


def test_pick_question_defaults_to_most_sides_then_all() -> None:
    assert tqr.pick_question(
        None, SLUGS, {"data-centers.p2-siting": 5, "data-centers.p1-moratorium": 2}
    ) == (
        "data-centers.p2-siting",
        "most_sides",
    )
    # A tie goes to the menu's order.
    assert tqr.pick_question(
        None, SLUGS, {"data-centers.p3-incentives": 2, "data-centers.p1-moratorium": 2}
    )[0] == ("data-centers.p1-moratorium")
    assert tqr.pick_question(None, SLUGS, {}) == ("all", "no_sides")
    assert tqr.pick_question("all", SLUGS, {}) == ("all", "explicit")
    with pytest.raises(HTTPException) as e:
        tqr.pick_question("traffic-safety.p1-speed", SLUGS, {})
    assert e.value.status_code == 422


def test_counties_of_a_state_with_the_default_question(get) -> None:
    conn = _Conn(
        sided=[{"proposition_slug": "data-centers.p2-siting", "sided": 5}],
        areas=[
            _area(
                "01073",
                meetings_read=10,
                meetings_found=30,
                public_for=1,
                public_against=2,
                public_both=1,
                votes_passed=3,
            ),
            _area("01001", meetings_read=2, meetings_found=4),
            _area(None, meetings_read=1, meetings_found=1, public_against=1),
        ],
        found=93,
        quotes=[
            {
                "area_id": "01073",
                "video_id": "v1",
                "start_seconds": 61,
                "proposition_slug": "data-centers.p2-siting",
                "side": "against",
                "speaker_group": "public",
                "speaker_display": "Jane D.",
                "quote": "Not here.",
            },
        ],
    )
    r = get(conn, state="al")
    assert r.status_code == 200, r.text
    d = r.json()
    assert (
        d["area_level"] == "county"
        and d["state_code"] == "AL"
        and d["state"] == "Alabama"
    )
    assert d["available"] is True and d["topic_id"] == 7
    assert (
        d["question"] == "data-centers.p2-siting"
        and d["default_reason"] == "most_sides"
    )
    assert d["question_label"] == "allow a data center at the proposed location"
    assert d["sides_comparable"] is True
    assert [q["slug"] for q in d["questions"]] == SLUGS
    # #3400: the per-scope resident-sided meetings, one entry per question (0 where residents took no side).
    assert set(d["sided_by_question"]) == set(SLUGS)
    assert d["sided_by_question"]["data-centers.p2-siting"] == 5
    assert [
        v for k, v in d["sided_by_question"].items() if k != "data-centers.p2-siting"
    ] == [0] * (len(SLUGS) - 1)
    assert [a["area_id"] for a in d["areas"]] == ["01073", "01001"]
    top = d["areas"][0]
    assert top["public_against"] == 2 and top["governments"] == ["Town A"]
    # #3195: a vote is on an item, not a question: the counts are served under every question.
    assert top["votes_passed"] == 3 and top["votes_failed"] == 0
    assert (
        top["quotes"][0]["speaker_display"] == "Jane D."
        and top["quotes"][0]["start_seconds"] == 61
    )
    assert d["unplaced"]["meetings_read"] == 1 and d["unplaced"]["public_against"] == 1
    assert d["totals"]["meetings_read"] == 13 and d["totals"]["meetings_found"] == 93
    assert d["loaded_at"].startswith("2026-12-10")
    areas_call = next(p for s, p in conn.calls if s is tqr._AREAS_SQL)
    assert areas_call == (7, "AL", "data-centers.p2-siting")


def test_counts_from_open_publica_are_marked_for_the_area_and_the_total(get) -> None:
    """#3933: the page credits Open Publica wherever its summaries are part of the counts, and only there."""
    conn = _Conn(
        areas=[
            _area("01073", meetings_read=4, public_for=1, includes_openpublica=True),
            _area("01001", meetings_read=2, includes_openpublica=False),
        ],
    )
    d = get(conn, state="al").json()
    assert [a["includes_openpublica"] for a in d["areas"]] == [True, False]
    assert d["totals"]["includes_openpublica"] is True
    assert d["unplaced"]["includes_openpublica"] is False


def test_the_open_publica_mark_survives_a_serving_copy_without_the_column() -> None:
    """A column named outright would make the whole route answer "unavailable" on an older copy."""
    assert "to_jsonb(topic_place_reading) ->> 'speakers_source'" in tqr._AREAS_SQL


def test_states_on_the_national_map_under_all(get) -> None:
    conn = _Conn(
        areas=[_area("AL", meetings_read=38, votes_passed=2, votes_failed=1)], found=120
    )
    d = get(conn, question="all").json()
    assert d["area_level"] == "state" and d["state_code"] is None
    assert (
        d["question"] == "all"
        and d["default_reason"] == "explicit"
        and d["sides_comparable"] is False
    )
    assert d["areas"][0]["name"] == "Alabama" and d["areas"][0]["votes_passed"] == 2
    assert d["totals"]["votes_failed"] == 1
    quotes_call = next(p for s, p in conn.calls if s is tqr._QUOTES_SQL)
    assert quotes_call == (7, None, "all", SLUGS)


def test_a_question_from_another_topic_is_422(get) -> None:
    assert get(_Conn(), question="traffic-safety.p1-speed").status_code == 422


def test_unknown_topic_is_404(get) -> None:
    assert get(_Conn(topic={}), topic="nope").status_code == 404


def test_a_topic_without_read_questions_is_empty(get) -> None:
    d = get(_Conn(questions=[])).json()
    assert d["available"] is False and d["areas"] == [] and d["questions"] == []
    assert (
        get(_Conn(questions=[]), question="data-centers.p2-siting").status_code == 422
    )


def test_unpublished_reads_are_unavailable_not_an_error(get) -> None:
    d = get(
        _Conn(
            error=asyncpg.exceptions.UndefinedTableError(
                "relation topic_question does not exist"
            )
        )
    ).json()
    assert d["available"] is False and d["areas"] == []


def test_a_database_failure_is_503(get) -> None:
    assert get(_Conn(error=RuntimeError("boom"))).status_code == 503


def test_registered_in_both_apps() -> None:
    for name in ("api/main.py", "api/app.py"):
        text = Path(name).read_text(encoding="utf-8")
        assert "topic_question_readings_routes.router" in text, name


def test_compare_layers_votes_and_divergence_per_area(get) -> None:
    """#3195: the votes layer's counts and evidence, and the divergence counts and quotes, per area and in the totals."""
    conn = _Conn(
        sided=[{"proposition_slug": "data-centers.p2-siting", "sided": 3}],
        areas=[
            _area("01073", meetings_read=4, votes_passed=2, votes_failed=1),
            _area("01001", meetings_read=2),
        ],
        votes=[
            {
                "area_id": "01073",
                "video_id": "v9",
                "start_seconds": 3111,
                "item_title": "Data center zoning ordinance",
                "ayes": 7,
                "nays": 2,
                "result": "passed",
                "motion_by": "Councilor A.",
                "jurisdiction_name": "Town A",
            },
            {
                "area_id": "01073",
                "video_id": "v9",
                "item_title": "Moratorium",
                "result": "failed",
            },
        ],
        divergence=[
            {
                "area_id": "01073",
                "divergent_meetings": 1,
                "same_side_meetings": 0,
                "both_sided_meetings": 1,
            },
            {
                "area_id": "01001",
                "divergent_meetings": 0,
                "same_side_meetings": 2,
                "both_sided_meetings": 3,
            },
        ],
        divergence_quotes=[
            {
                "area_id": "01073",
                "video_id": "v9",
                "proposition_slug": "data-centers.p2-siting",
                "side": "for",
                "speaker_group": "official",
                "quote": "We should allow it.",
            },
        ],
    )
    d = get(conn, state="AL").json()
    top, other = d["areas"]
    assert (
        top["votes"][0]["item_title"] == "Data center zoning ordinance"
        and top["votes"][0]["start_seconds"] == 3111
    )
    assert top["votes"][0]["ayes"] == 7 and top["votes"][1]["result"] == "failed"
    assert (
        top["divergent_meetings"] == 1
        and top["divergence_quotes"][0]["speaker_group"] == "official"
    )
    assert (
        other["votes"] == []
        and other["same_side_meetings"] == 2
        and other["both_sided_meetings"] == 3
    )
    t = d["totals"]
    assert (t["votes_passed"], t["votes_failed"]) == (2, 1)
    assert (
        t["divergent_meetings"],
        t["same_side_meetings"],
        t["both_sided_meetings"],
    ) == (1, 2, 4)
    assert next(p for s, p in conn.calls if s is tqr._VOTES_SQL) == (7, "AL")
    assert next(p for s, p in conn.calls if s is tqr._DIVERGENCE_SQL) == (
        7,
        "AL",
        "data-centers.p2-siting",
        SLUGS,
    )


def test_vote_and_divergence_sql_read_only_checked_reads() -> None:
    """#3195: never Jev; officials' sides are what they said; a bare speaker label is not served as a mover."""
    for sql in (tqr._VOTES_SQL, tqr._DIVERGENCE_SQL, tqr._DIVERGENCE_QUOTES_SQL):
        assert "jev" not in sql.lower()
        assert "is_public_meeting IS NOT FALSE" in sql
    assert "meeting_reading_vote" in tqr._VOTES_SQL and "speaker[ _]?" in tqr._VOTES_SQL
    assert (
        "meeting_reading_side" in tqr._DIVERGENCE_SQL
        and "quote_served" in tqr._DIVERGENCE_QUOTES_SQL
    )


def _op(area_id: str, **v: Any) -> dict[str, Any]:
    row = {
        "area_id": area_id,
        "openpublica_meeting_vote_id": "op1",
        "video_id": "openpublica:m1",
        "meeting_url": "https://www.openpublica.com/meetings/m1",
        "item_title": "Data Center Suspension Hearing",
        "ayes": None,
        "nays": None,
        "result": "approved",
        "members_opposed": [],
        "jurisdiction_name": "City A",
    }
    row.update(v)
    return row


def test_openpublica_votes_carry_tally_and_officials_who_voted_no(get) -> None:
    """#3285: a tally and the named opposed officials; reads keep source 'reading'; no tally stays null."""
    conn = _Conn(
        sided=[{"proposition_slug": "data-centers.p2-siting", "sided": 1}],
        areas=[_area("01073", meetings_read=2, votes_passed=1)],
        votes=[
            {
                "area_id": "01073",
                "video_id": "v9",
                "item_title": "Zoning",
                "ayes": 5,
                "nays": 0,
                "result": "passed",
                "area_votes_split": 0,
                "area_votes_unanimous": 1,
            }
        ],
        openpublica=[
            _op("01073", ayes=8, nays=1, members_opposed='["Councilor Williams"]'),
            _op(
                "01073",
                openpublica_meeting_vote_id="op2",
                item_title="No tally",
                members_opposed=["Council Member B"],
            ),
            _op("01073", openpublica_meeting_vote_id="op3", ayes=6, nays=0),
        ],
    )
    d = get(conn, state="AL").json()
    top = d["areas"][0]
    by_title = {v["item_title"]: v for v in top["votes"]}
    ops = [v for v in top["votes"] if v["source"] == "openpublica"]
    tallied = next(v for v in ops if v["nays"] == 1)
    assert tallied["ayes"] == 8 and tallied["members_opposed"] == ["Councilor Williams"]
    assert tallied["meeting_url"] == "https://www.openpublica.com/meetings/m1"
    untallied = by_title["No tally"]
    assert untallied["ayes"] is None and untallied["nays"] is None
    assert untallied["members_opposed"] == ["Council Member B"]
    read = by_title["Zoning"]
    assert (
        read["source"] == "reading"
        and read["members_opposed"] is None
        and read["meeting_url"] is None
    )
    # reads: 1 unanimous; Open Publica: 1 split, 1 unanimous; the untallied vote is in neither
    assert (top["votes_split"], top["votes_unanimous"]) == (1, 2)
    assert (d["totals"]["votes_split"], d["totals"]["votes_unanimous"]) == (1, 2)


def test_openpublica_only_area_still_shows_its_votes_and_other_topics_skip_it(
    get,
) -> None:
    conn = _Conn(
        areas=[],
        openpublica=[_op("01073", ayes=7, nays=2, members_opposed=["A", "B"])],
    )
    d = get(conn, state="AL").json()
    assert [a["area_id"] for a in d["areas"]] == ["01073"]
    a = d["areas"][0]
    assert (
        a["votes_split"] == 1
        and a["votes_unanimous"] == 0
        and a["governments"] == ["City A"]
    )
    assert a["votes"][0]["members_opposed"] == ["A", "B"]
    other = _Conn(
        topic={"topic_id": 8, "query_id": "housing"},
        openpublica=[_op("01073", ayes=7, nays=2)],
    )
    r = get(other, topic="housing", state="AL").json()
    assert r["areas"] == [] and not any(
        s is tqr._OPENPUBLICA_VOTES_SQL for s, _ in other.calls
    )


def test_openpublica_sql_reads_public_not_gold() -> None:
    sql = tqr._OPENPUBLICA_VOTES_SQL.lower()
    assert "openpublica_meeting_vote" in sql and "topic_decision" in sql and "d.topic_id = $1" in sql
    assert "gold." not in sql and "bronze." not in sql


def _read_vote(area: str = "01073", **o: Any) -> dict[str, Any]:
    return {
        "area_id": area,
        "video_id": "Vr_4H8kdZdE",
        "start_seconds": 5166,
        "item_title": "Zoning text amendment",
        "result": "passed",
        **o,
    }


def test_transcript_tally_wins_and_keeps_the_read_for_audit(get) -> None:
    """#3311: the roll call heard in the meeting (5-2) is served over the read's 7-0, the read kept in read_ayes/read_nays."""
    conn = _Conn(
        sided=[{"proposition_slug": "data-centers.p2-siting", "sided": 1}],
        areas=[_area("01073", meetings_read=2, votes_passed=1)],
        votes=[
            _read_vote(
                ayes=5,
                nays=2,
                read_ayes=7,
                read_nays=0,
                tally_source="transcript",
                area_votes_split=1,
                area_votes_unanimous=0,
            ),
            _read_vote(
                start_seconds=4253,
                ayes=6,
                nays=0,
                tally_source="transcript",
                area_votes_split=1,
                area_votes_unanimous=0,
            ),
            _read_vote(
                start_seconds=100,
                ayes=4,
                nays=0,
                tally_source="reading",
                area_votes_split=1,
                area_votes_unanimous=0,
            ),
        ],
    )
    top = get(conn, state="AL").json()["areas"][0]
    by_t = {v["start_seconds"]: v for v in top["votes"]}
    v = by_t[5166]
    assert (
        v["ayes"],
        v["nays"],
        v["read_ayes"],
        v["read_nays"],
        v["tally_source"],
    ) == (5, 2, 7, 0, "transcript")
    # the read's own values are set only where they differ
    assert (
        by_t[4253]["read_ayes"] is None and by_t[4253]["tally_source"] == "transcript"
    )
    assert (
        by_t[100]["tally_source"] == "reading"
        and not by_t[100]["voice_vote_no_opposition"]
    )
    assert (top["votes_split"], top["votes_unanimous"]) == (1, 0)


def test_voice_vote_with_no_opposition_counts_unanimous_and_invents_no_numbers(
    get,
) -> None:
    conn = _Conn(
        sided=[{"proposition_slug": "data-centers.p2-siting", "sided": 1}],
        areas=[_area("01073", meetings_read=2, votes_passed=1)],
        # no area_votes_* keys: the Python fallback count is used
        votes=[
            _read_vote(
                video_id="bV46SU4-ZQs",
                start_seconds=1968,
                ayes=None,
                nays=None,
                voice_vote_no_opposition=True,
            )
        ],
    )
    top = get(conn, state="AL").json()["areas"][0]
    v = top["votes"][0]
    assert (
        v["voice_vote_no_opposition"] is True
        and v["ayes"] is None
        and v["nays"] is None
        and v["tally_source"] is None
    )
    assert (top["votes_split"], top["votes_unanimous"]) == (0, 1)


def test_openpublica_votes_keep_their_own_counts_and_say_so(get) -> None:
    conn = _Conn(
        sided=[{"proposition_slug": "data-centers.p2-siting", "sided": 1}],
        areas=[_area("01073", meetings_read=2)],
        openpublica=[
            _op("01073", ayes=8, nays=1),
            _op("01073", openpublica_meeting_vote_id="op2", ayes=None, nays=None),
        ],
    )
    votes = get(conn, state="AL").json()["areas"][0]["votes"]
    tallied = next(v for v in votes if v["ayes"] == 8)
    assert tallied["tally_source"] == "openpublica" and tallied["read_ayes"] is None
    assert next(v for v in votes if v["ayes"] is None)["tally_source"] is None


def test_missing_meeting_vote_table_falls_back_to_the_reads_tallies(get) -> None:
    conn = _Conn(
        sided=[{"proposition_slug": "data-centers.p2-siting", "sided": 1}],
        areas=[_area("01073", meetings_read=2, votes_passed=1)],
        votes=[
            _read_vote(
                ayes=7,
                nays=0,
                tally_source="reading",
                area_votes_split=0,
                area_votes_unanimous=1,
            )
        ],
        no_rule_votes=True,
    )
    top = get(conn, state="AL").json()["areas"][0]
    assert top["votes"][0]["ayes"] == 7 and top["votes"][0]["tally_source"] == "reading"
    assert any(sql is tqr._VOTES_SQL_READ_ONLY for sql, _ in conn.calls)


def test_votes_sql_matches_the_nearest_rule_vote_within_the_window() -> None:
    sql = tqr._VOTES_SQL
    assert "LEFT JOIN LATERAL" in sql and "meeting_vote" in sql and "<= 120" in sql
    assert (
        "ORDER BY abs(mv.start_seconds - v.start_seconds)" in sql
        and "no_opposition" in sql
    )
    assert "meeting_vote" not in tqr._VOTES_SQL_READ_ONLY.replace(
        "meeting_reading_vote", ""
    )


def test_rule_tally_with_fewer_voters_never_replaces_the_read() -> None:
    # #3311: a partial roll call (captions caught 3 of 4) or the rule-suspension roll call just before the item's vote
    # must not turn a read 4-0 into 3-0; the transcript wins only with at least as many voters.
    sql = tqr._VOTES_SQL
    assert "rv.ayes + rv.nays >= v.ayes + v.nays" in sql
    assert "CASE WHEN v.rule_wins THEN v.rule_ayes ELSE v.ayes END AS ayes" in sql
    assert "false AS rule_wins" in tqr._VOTES_SQL_READ_ONLY


# --- #3566: why people were for or against ------------------------------------------------------------------------


def _reason(
    level: str, key: str, side: str, reason_key: str, speakers: int, **kw: Any
) -> dict[str, Any]:
    kind = "reason" if ":" in reason_key else reason_key
    return {
        "place_level": level, "place_key": key, "side": side, "voice": kw.pop("voice", "resident"),
        "reason_key": reason_key, "reason_kind": kind, "reason_id": reason_key if kind == "reason" else None,
        "speakers": speakers, "meetings": kw.pop("meetings", 1), "example_quote": kw.pop("quote", None),
        "example_speaker_display": kw.pop("speaker", None), "example_video_id": "vid1", "example_video_url": None,
        "example_start_seconds": 61, "list_version": 1, "label": kw.pop("label", reason_key.rsplit(":", 1)[-1]),
        "family_label": "Say, process and oversight", "display_order": kw.pop("order", 1),
    }  # fmt: skip


def test_reasons_per_area_and_scope_one_quote_each(get) -> None:
    q = "data-centers.p2-siting"
    rows = [
        _reason("state", "AL", "against", f"{q}:against:no-say", 6, quote="I want to have a public hearing", speaker="Jane D.", label="Residents had no say"),
        _reason("state", "AL", "against", f"{q}:against:weak-rules", 4, label="Rules too weak", order=5),
        _reason("state", "AL", "against", "no_reason_given", 7),
        _reason("state", "AL", "against", "other", 2),
        _reason("state", "AL", "for", f"{q}:for:site-suits-it", 2, voice="applicant", label="This site suits it"),
        _reason("county", "01073", "against", f"{q}:against:no-say", 3, label="Residents had no say"),
        _reason("county", "01073", "for", "no_reason_given", 1),
    ]  # fmt: skip
    conn = _Conn(
        sided=[{"proposition_slug": q, "sided": 5, "divided": 2}],
        areas=[_area("01073", meetings_read=3, public_against=2)],
        reasons=rows,
    )
    body = get(conn, state="AL", question=q).json()
    assert body["question"] == q
    scope = body["reasons"]
    assert [r["reason_id"] for r in scope] == [
        f"{q}:against:no-say",
        f"{q}:against:weak-rules",
        f"{q}:for:site-suits-it",
    ]
    assert (
        scope[0]["speakers"] == 6
        and scope[0]["quote"] == "I want to have a public hearing"
    )
    assert scope[0]["speaker_display"] == "Jane D." and scope[0]["start_seconds"] == 61
    assert scope[2]["voice"] == "applicant"
    assert body["no_reason_speakers"] == {"for": 0, "against": 7}
    assert body["other_reason_speakers"] == {"for": 0, "against": 2}
    assert body["reason_list_version"] == 1
    area = body["areas"][0]
    assert [r["label"] for r in area["reasons"]] == ["Residents had no say"]
    assert area["no_reason_speakers"] == {"for": 1, "against": 0}
    _sql, params = next(c for c in conn.calls if c[0] is tqr._REASONS_SQL)
    assert params == (q, "AL")


def test_reasons_cap_per_side_and_voice() -> None:
    q = "license-plate-readers.q-cameras"
    rows = [
        _reason("national", "US", "against", f"{q}:against:r{i}", 20 - i)
        for i in range(10)
    ]
    rows += [_reason("national", "US", "for", f"{q}:for:f1", 1)]
    out = tqr.shape_reasons(rows)
    against = [r for r in out["reasons"] if r.side == "against"]
    assert len(against) == tqr.REASONS_PER_SIDE
    assert [r.speakers for r in against] == sorted(
        (r.speakers for r in against), reverse=True
    )
    assert any(r.side == "for" for r in out["reasons"])
    assert tqr.shape_reasons([])["reason_list_version"] is None


def test_no_reasons_under_all_or_before_publish(get) -> None:
    conn = _Conn(
        sided=[],
        areas=[_area("AL", meetings_read=2)],
        reasons=[_reason("state", "AL", "against", "x:against:y", 3)],
    )
    body = get(conn, question="all").json()
    assert body["reasons"] == [] and body["reason_list_version"] is None
    assert not any(c[0] is tqr._REASONS_SQL for c in conn.calls)
    missing = _Conn(sided=[{"proposition_slug": "data-centers.p2-siting", "sided": 1, "divided": 0}],
                    areas=[_area("AL", meetings_read=2)], no_reasons_table=True)  # fmt: skip
    body = get(missing, question="data-centers.p2-siting").json()
    assert body["available"] is True and body["reasons"] == []
    assert body["areas"][0]["no_reason_speakers"] == {"for": 0, "against": 0}


# --- #3595: problem statement and For / Against cards -------------------------------------------------------------


def _card(
    level: str,
    key: str,
    side: str,
    reason_key: str,
    speakers: int,
    card_id: str,
    **kw: Any,
) -> dict[str, Any]:
    row = _reason(
        level,
        key,
        side,
        reason_key,
        speakers,
        **{k: v for k, v in kw.items() if k not in ("moral", "cause", "frame")},
    )
    row.update(
        topic_place_reason_id=card_id,
        moral_evaluation=kw.get("moral"),
        cause=kw.get("cause"),
        everyday_frame=kw.get("frame"),
    )
    return row  # fmt: skip


def _person(card_id: str, rank: int, display: str | None, **kw: Any) -> dict[str, Any]:
    return {
        "topic_place_reason_id": card_id, "voice": kw.get("voice", "resident"), "person_rank": rank,
        "speaker_display": display, "jurisdiction_name": kw.get("place", "Tuscaloosa"), "quote": kw.get("quote"),
        "video_id": "vid9", "video_url": "https://youtu.be/vid9", "start_seconds": 125,
    }  # fmt: skip


def test_cards_carry_moral_cause_frame_and_people(get) -> None:
    q = "license-plate-readers.q-cameras"
    rows = [
        _card("state", "AL", "against", f"{q}:against:records-everyone", 5, "c1",
              moral="Tracking everyone who drives through town is wrong.",
              cause="The cameras keep a record of everyone, not just suspects.", frame="Privacy, rights and the law"),
        _card("state", "AL", "for", f"{q}:for:fights-crime", 2, "c2", frame="Crime and policing"),
        _reason("state", "AL", "against", "no_reason_given", 3),
    ]  # fmt: skip
    people = [
        _person("c1", 1, "Pat R.", quote="they track everyone who drives by"),
        _person("c1", 2, None),
        _person("c2", 1, None, voice="applicant"),
    ]
    conn = _Conn(
        topic={"topic_id": 7, "query_id": "license-plate-readers"},
        questions=[{"proposition_slug": q, "label": "keep the cameras", "for_label": "Wants the cameras", "against_label": "Against the cameras"}],
        sided=[{"proposition_slug": q, "sided": 4, "divided": 1}],
        areas=[_area("01125", meetings_read=2)],
        reasons=rows,
        people=people,
        problem="Police want to solve more crimes, and license plate cameras record every car that passes.",
    )  # fmt: skip
    body = get(conn, "license-plate-readers", state="AL", question=q).json()
    assert body["problem_statement"].startswith("Police want to solve more crimes")
    against, for_ = body["reasons"]
    assert (
        against["moral_evaluation"]
        == "Tracking everyone who drives through town is wrong."
    )
    assert (
        against["cause"] == "The cameras keep a record of everyone, not just suspects."
    )
    assert against["everyday_frame"] == "Privacy, rights and the law"
    assert against["people_count"] == 5 and len(against["people"]) == 2
    assert against["people"][0] == {
        "display": "Pat R.", "role": "resident", "place": "Tuscaloosa", "quote": "they track everyone who drives by",
        "video_id": "vid9", "video_url": "https://youtu.be/vid9", "start_seconds": 125,
        "person_id": None, "representing_organization": None, "representative_role": None, "master_org_id": None,
    }  # fmt: skip
    assert against["people"][1]["display"] is None
    # nothing is made up: a card with no served judgment says so with null, not with invented words
    assert for_["moral_evaluation"] is None and for_["cause"] is None
    assert for_["people"][0]["role"] == "applicant"
    _sql, params = next(c for c in conn.calls if c[0] is tqr._REASON_PEOPLE_SQL)
    assert sorted(params[0]) == ["c1", "c2"] and params[1] == tqr.PEOPLE_PER_REASON


def test_cards_fall_back_when_the_serving_copy_predates_them(get) -> None:
    q = "data-centers.p2-siting"
    old = _Conn(
        sided=[{"proposition_slug": q, "sided": 1, "divided": 0}],
        areas=[_area("AL", meetings_read=2)],
        reasons=[_reason("national", "US", "against", f"{q}:against:no-say", 3, label="Residents had no say")],
        no_card_columns=True,
        no_problem_column=True,
    )  # fmt: skip
    body = get(old, question=q).json()
    assert body["problem_statement"] is None
    assert body["reasons"][0]["label"] == "Residents had no say"
    assert (
        body["reasons"][0]["moral_evaluation"] is None
        and body["reasons"][0]["people"] == []
    )
    assert any(c[0] is tqr._REASONS_SQL_V1 for c in old.calls)
    no_people = _Conn(
        sided=[{"proposition_slug": q, "sided": 1, "divided": 0}],
        areas=[_area("AL", meetings_read=2)],
        reasons=[_card("national", "US", "against", f"{q}:against:no-say", 3, "c1", moral="They should ask us first.")],
        no_people_table=True,
    )  # fmt: skip
    from api.ttl_cache import clear_ttl_cache

    clear_ttl_cache()  # the same request again, on a new serving copy
    body = get(no_people, question=q).json()
    assert body["reasons"][0]["moral_evaluation"] == "They should ask us first."
    assert (
        body["reasons"][0]["people"] == [] and body["reasons"][0]["people_count"] == 3
    )


def test_people_are_capped_per_card() -> None:
    q = "x.q"
    row = _card("national", "US", "against", f"{q}:against:r", 40, "c1", moral="Wrong.")
    row["people"] = [_person("c1", i, f"P{i} Q.") for i in range(1, 30)]
    out = tqr.shape_reasons([row])["reasons"][0]
    assert len(out.people) == tqr.PEOPLE_PER_REASON and out.people_count == 40


def test_official_voice_and_question_kind_served(get) -> None:
    q = "data-centers.p2-siting"
    # Mixed voices: official no_reason_given and other MUST NOT count toward resident totals,
    # and REASONS_PER_SIDE applies independently per (side, voice).
    rows = [
        _card("national", "US", "against", f"{q}:against:r-off", 20, "c-off", voice="official", moral="Grid strain."),
        {"reason_kind": "no_reason_given", "side": "against", "voice": "official", "speakers": 5},
        {"reason_kind": "other", "side": "against", "voice": "official", "speakers": 3},
        {"reason_kind": "no_reason_given", "side": "against", "voice": "resident", "speakers": 2},
        {"reason_kind": "other", "side": "against", "voice": "resident", "speakers": 1},
    ]
    rows[0]["people"] = [_person("c-off", 1, "Mayor Smith", voice="official")]
    for i in range(tqr.REASONS_PER_SIDE + 2):
        rows.append(_card("national", "US", "against", f"{q}:against:res-{i}", 10 - i, f"c-r-{i}", voice="resident"))
        rows.append(_card("national", "US", "against", f"{q}:against:off-{i}", 10 - i, f"c-o-{i}", voice="official"))
    shaped = tqr.shape_reasons(rows)
    by_voice: dict[str, list] = {}
    for item in shaped["reasons"]:
        by_voice.setdefault(item.voice, []).append(item)
    assert len(by_voice["resident"]) == tqr.REASONS_PER_SIDE
    assert len(by_voice["official"]) == tqr.REASONS_PER_SIDE
    assert shaped["no_reason_speakers"].against == 2
    assert shaped["other_reason_speakers"].against == 1
    off_card = next(x for x in by_voice["official"] if x.reason_id == f"{q}:against:r-off")
    assert off_card.people[0].role == "official"
    assert off_card.people[0].display == "Mayor Smith"

    # HTTP route carries question_kind on both top-level response and questions[]
    qs = [{**QUESTIONS[0], "question_kind": "decision"}, {**QUESTIONS[1], "question_kind": "general"}]
    conn = _Conn(
        questions=qs,
        sided=[{"proposition_slug": qs[0]["proposition_slug"], "sided": 2, "divided": 1}],
        areas=[_area("AL", meetings_read=2)],
    )
    from api.ttl_cache import clear_ttl_cache

    clear_ttl_cache()
    body = get(conn, question=qs[0]["proposition_slug"]).json()
    assert body["question_kind"] == "decision"
    assert {item["slug"]: item["question_kind"] for item in body["questions"]} == {
        qs[0]["proposition_slug"]: "decision",
        qs[1]["proposition_slug"]: "general",
    }

    # Older serving schema without question_kind falls back cleanly to _QUESTIONS_SQL_LEGACY
    legacy = _Conn(
        questions=QUESTIONS,
        sided=[{"proposition_slug": QUESTIONS[0]["proposition_slug"], "sided": 2, "divided": 1}],
        areas=[_area("AL", meetings_read=2)],
        no_question_kind_column=True,
    )
    clear_ttl_cache()
    legacy_body = get(legacy, question=QUESTIONS[0]["proposition_slug"]).json()
    assert legacy_body["question_kind"] is None
    assert any(c[0] is tqr._QUESTIONS_SQL_LEGACY for c in legacy.calls)


def test_decision_context_caps_independently_and_falls_back(get) -> None:
    q = "short-term-rentals.q-restrict"
    rows = []
    for i in range(tqr.REASONS_PER_SIDE + 2):
        rows.append(
            {
                **_card("national", "US", "for", f"{q}:for:v-{i}", 20 - i, f"cv-{i}"),
                "decision_context": "vote",
            }
        )
        rows.append(
            {
                **_card("national", "US", "for", f"{q}:for:d-{i}", 15 - i, f"cd-{i}"),
                "decision_context": "discussion",
            }
        )
    shaped = tqr.shape_reasons(rows)
    by_ctx: dict[str, list] = {}
    for item in shaped["reasons"]:
        by_ctx.setdefault(item.decision_context or "", []).append(item)
    assert len(by_ctx["vote"]) == tqr.REASONS_PER_SIDE
    assert len(by_ctx["discussion"]) == tqr.REASONS_PER_SIDE

    # Fallback when serving copy lacks decision_context column (#5982)
    q_old = "data-centers.p2-siting"
    old = _Conn(
        sided=[{"proposition_slug": q_old, "sided": 2, "divided": 1}],
        areas=[_area("AL", meetings_read=2)],
        reasons=[
            _card("national", "US", "for", f"{q_old}:for:r1", 4, "c1", moral="Keep rules.")
        ],
        no_decision_context_column=True,
    )
    from api.ttl_cache import clear_ttl_cache

    clear_ttl_cache()
    resp = get(old, question=q_old)
    assert resp.status_code == 200
    body = resp.json()
    assert body["reasons"][0]["decision_context"] is None
    assert body["reasons"][0]["moral_evaluation"] == "Keep rules."
    assert any(c[0] is tqr._REASONS_SQL_NO_CONTEXT for c in old.calls)


def test_reason_people_expose_official_id_and_orgs_with_legacy_fallback(get) -> None:
    q = "data-centers.p2-siting"
    conn = _Conn(
        sided=[{"proposition_slug": q, "sided": 3, "divided": 1}],
        areas=[_area("AL", meetings_read=2)],
        reasons=[_card("national", "US", "for", f"{q}:for:jobs", 3, "c1", moral="Helps jobs.")],
        people=[
            {
                **_person("c1", 1, "Mayor Smith", voice="official"),
                "person_id": "off-smith",
                "representing_organization": "Should Not Appear",
                "representative_role": "owner",
                "master_org_id": "org-ignored",
            },
            {
                **_person("c1", 2, None, voice="applicant"),
                "person_id": "should-not-appear",
                "representing_organization": "Flock Safety",
                "representative_role": "representative",
                "master_org_id": "org-flock",
            },
            {
                **_person("c1", 3, "Jane D.", voice="resident"),
                "person_id": None,
                "representing_organization": "Joe's Hardware",
                "representative_role": "owner",
                "master_org_id": None,
            },
        ],
    )
    from api.ttl_cache import clear_ttl_cache

    clear_ttl_cache()
    body = get(conn, question=q).json()
    people = body["reasons"][0]["people"]
    assert people[0]["person_id"] == "off-smith"
    assert people[0]["representing_organization"] is None
    assert people[0]["master_org_id"] is None
    assert people[1]["person_id"] is None
    assert people[1]["representing_organization"] == "Flock Safety"
    assert people[1]["master_org_id"] == "org-flock"
    assert people[2]["representing_organization"] == "Joe's Hardware"
    assert people[2]["representative_role"] == "owner"
    assert people[2]["master_org_id"] is None

    # Older serving copy without person_id / org columns falls back cleanly
    legacy = _Conn(
        sided=[{"proposition_slug": q, "sided": 3, "divided": 1}],
        areas=[_area("AL", meetings_read=2)],
        reasons=[_card("national", "US", "for", f"{q}:for:jobs", 3, "c1", moral="Helps jobs.")],
        people=[_person("c1", 1, "Jane D.", voice="resident")],
        no_person_org_columns=True,
    )
    clear_ttl_cache()
    legacy_body = get(legacy, question=q).json()
    assert legacy_body["reasons"][0]["people"][0]["person_id"] is None
    assert legacy_body["reasons"][0]["people"][0]["representing_organization"] is None
    assert any(c[0] is tqr._REASON_PEOPLE_SQL_LEGACY for c in legacy.calls)
