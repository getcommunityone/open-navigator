"""#5831: "What people are talking about" for a reader with a town: only the town, its county and its school boards, never the
state. ``town_id`` on ``/api/data-centers/comment-metrics``, ``/comment-meetings`` and ``/api/meeting-quotes``, and
``/api/topics/{topic}/town-sides``.

The pool is faked; no database. The queries were run by hand against the local warehouse (the PR says what they gave).
"""

from __future__ import annotations

import asyncio
import re
from contextlib import asynccontextmanager

import asyncpg
import httpx
import pytest
from fastapi import FastAPI, HTTPException

import api.routes.data_center_comments as dcc
import api.routes.data_center_drill as drill
import api.routes.meeting_quotes as mq
import api.routes.topic_question_readings as tqr
from api.routes.data_centers import build_scope
from api.town_governments import town_governments

ID = "testville_0100001"
PLACE = {"jurisdiction_id": ID, "name": "Testville (Testville and Test County)", "jurisdiction_type": "city",
         "state_code": "AL", "state": "Alabama", "county_name": None, "geoid": "0100001"}  # fmt: skip
COUNTY, BOARD = "test_01001", "testville_city_school_district_0100009"


def _gov(
    jid: str, name: str, kind: str, full: str | None = None, own: bool = True
) -> dict:
    return {"jurisdiction_id": jid, "name": name, "jurisdiction_type": kind, "full_name": full or name.lower(),
            "name_is_its_own": own}  # fmt: skip


GOVERNMENTS = [
    _gov(ID, "Testville", "city", "testville-test metropolitan government"),
    _gov(COUNTY, "Test County", "county"),
    _gov(BOARD, "Testville City School District", "school_district"),
]
IDS = [ID, ID, COUNTY, BOARD]
NAMES = [
    "testville",
    "testville-test metropolitan government",
    "test county",
    "testville city school district",
]
TOPIC = {"topic_id": 7, "query_id": "test-topic", "name": "Test topic"}
SITE = {
    "proposition_slug": "test.site",
    "label": "allow it",
    "for_label": "For it",
    "against_label": "Against it",
}


class Conn:
    def __init__(
        self,
        place=PLACE,
        boards=(BOARD,),
        governments=GOVERNMENTS,
        answers=None,
        counties=(),
    ):
        self.place, self.boards, self.governments, self.answers = (
            place,
            boards,
            governments,
            answers or {},
        )
        self.counties, self.asked_counties = counties, None
        self.calls: list[tuple[str, tuple]] = []

    def _answer(self, sql):
        return next((v for k, v in self.answers.items() if k in sql), None)

    async def fetchrow(self, sql, *a):
        if "FROM civicsearch_topic" in sql:
            return TOPIC
        if "FROM jurisdictions j WHERE" in sql:
            return self.place
        self.calls.append((sql, a))
        return self._answer(sql)

    async def fetch(self, sql, *a):
        assert len(set(re.findall(r"\$(\d+)", sql))) == len(a), sql
        if "FROM public_school" in sql:
            if isinstance(self.boards, Exception):
                raise self.boards
            self.school_sql = sql
            return [{"id": b} for b in self.boards]
        if "FROM zip_jurisdiction_overlap" in sql:
            if isinstance(self.counties, Exception):
                raise self.counties
            self.county_sql = sql
            return [{"id": c} for c in self.counties]
        if "WITH near AS" in sql:
            self.asked_boards, self.asked_counties = a[1:]
            return self.governments
        self.calls.append((sql, a))
        return self._answer(sql) or []


@pytest.fixture
def get(monkeypatch):
    def _get(conn, path, **params):
        class Pool:
            @asynccontextmanager
            async def acquire(self):
                yield conn

        async def pool():
            return Pool()

        app = FastAPI()
        for module in (dcc, drill, mq, tqr):
            monkeypatch.setattr(module, "get_db_pool", pool)
            app.include_router(module.router, prefix="/api")

        async def go():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://t"
            ) as c:
                return await c.get(path, params=params)

        return asyncio.run(go())

    return _get


def _town(conn=None):
    return asyncio.run(town_governments(conn or Conn(), ID))


# ── The governments ──────────────────────────────────────────────────────────────────────────────────────────────────


def test_a_town_is_itself_its_county_and_its_school_boards() -> None:
    conn = Conn()
    town = _town(conn)
    assert (town.served.name, town.served.state_code, town.served.state) == (
        "Testville",
        "AL",
        "Alabama",
    )
    assert [g.jurisdiction_type for g in town.served.governments] == [
        "city",
        "county",
        "school_district",
    ]
    assert (town.ids, town.names) == (IDS, NAMES)
    assert "WHERE jurisdiction_id = $1" in conn.school_sql and conn.asked_boards == [
        BOARD
    ]


def test_a_county_has_the_school_boards_of_the_schools_in_it_and_a_school_board_has_only_itself() -> (
    None
):
    county = Conn(place={**PLACE, "jurisdiction_type": "county"})
    _town(county)
    assert "WHERE county_jurisdiction_id = $1" in county.school_sql
    board = Conn(place={**PLACE, "jurisdiction_type": "school_district"})
    _town(board)
    assert board.asked_boards == []


def test_a_city_in_several_counties_is_counted_with_each_it_is_proven_to_have_residents_in() -> (
    None
):
    conn = Conn(counties=("test_01001", "other_01003"))
    _town(conn)
    assert conn.asked_counties == ["other_01003", "test_01001"]
    # Only where the ZIP code's own people can't add up otherwise.
    assert "p.population + c.population > p.zip_population" in conn.county_sql


@pytest.mark.parametrize("kind", ["town", "county", "school_district"])
def test_only_a_city_is_looked_for_in_other_counties(kind) -> None:
    conn = Conn(place={**PLACE, "jurisdiction_type": kind}, counties=("other_01003",))
    _town(conn)
    assert conn.asked_counties == []


def test_without_the_zip_table_the_city_keeps_its_one_county() -> None:
    conn = Conn(counties=asyncpg.UndefinedTableError("not there"))
    assert _town(conn).ids == IDS and conn.asked_counties == []


def test_a_name_that_could_mean_another_government_is_never_matched() -> None:
    town = _town(
        Conn(governments=[_gov(ID, "Testville", "town", own=False), GOVERNMENTS[1]])
    )
    assert town.ids == [ID, COUNTY] and town.names == [None, "test county"]


def test_without_the_school_table_the_town_and_its_county_still_count() -> None:
    conn = Conn(boards=asyncpg.UndefinedTableError("not there"))
    _town(conn)
    assert conn.asked_boards == []


@pytest.mark.parametrize(
    ("town_id", "place", "status"), [("a b", PLACE, 422), ("nope", None, 404)]
)
def test_an_id_we_cannot_use_is_an_error_not_the_whole_state(
    get, town_id, place, status
) -> None:
    for path in ("/api/data-centers/comment-metrics", "/api/data-centers/comment-meetings?concern=water_use",
                 "/api/meeting-quotes?topic=test-topic", "/api/topics/test-topic/town-sides"):  # fmt: skip
        conn = Conn(place=place)
        path, _, query = path.partition("?")
        assert (
            get(
                conn,
                path,
                town_id=town_id,
                **dict(p.split("=") for p in query.split("&") if p),
            ).status_code
            == status
        )
        assert conn.calls == []
    with pytest.raises(HTTPException):
        asyncio.run(town_governments(Conn(place=place), town_id))


# ── The counts ───────────────────────────────────────────────────────────────────────────────────────────────────────


def _scope():
    return asyncio.run(dcc.scope_for(Conn(), "GA", "Elsewhere", None, ID))


def test_every_block_of_the_counts_is_held_to_the_same_governments() -> None:
    queries = dcc.build_metric_queries(_scope(), 2026)
    for name, (sql, params) in queries.items():
        assert params[-3:] == [IDS, "AL", NAMES], name
        assert "GA" not in params and "elsewhere" not in params, name
        n = len(params)
        assert re.search(rf"jurisdiction_id = ANY\(\${n - 2}::text\[\]\)", sql), name
        # The state alone never lets a row in: only beside the whole name of one of the governments, on a row with no id.
        rows = rf"jurisdiction_id IS NULL AND (d\.)?state_code = \${n - 1} AND lower\(btrim\((d\.)?jurisdiction_name\)\) = ANY\(\${n}"
        assert (
            len(re.findall(r"state_code = ", sql)) == len(re.findall(rows, sql)) >= 1
        ), name


def test_a_speaker_on_a_record_with_no_id_counts_for_their_government() -> None:
    town_sql = dcc.build_metric_queries(_scope(), 2026)["totals"][0]
    assert (
        "count(DISTINCT coalesce(jurisdiction_id, ($2::text[])[array_position($4::text[], lower(btrim(jurisdiction_name)))]))"
        in town_sql
    )
    for scope in (
        build_scope(None, None, None),
        build_scope("AL", None, None),
        build_scope("AL", "Testville", None),
    ):
        assert (
            "count(DISTINCT jurisdiction_id) AS governments"
            in dcc.build_metric_queries(scope, 2026)["totals"][0]
        )


def test_the_answer_says_which_town_and_which_governments(get) -> None:
    totals = [
        {
            "comments": 10,
            "segments": 12,
            "governments": 1,
            "meetings": 2,
            "multi_concern": 3,
            "ai": 0,
        }
    ]
    conn = Conn(
        answers={"AS multi_concern": totals, "FROM segmented_meeting": [{"n": 4}]}
    )
    body = get(conn, "/api/data-centers/comment-metrics", town_id=ID).json()
    assert (body["comments"], body["governments"], body["meetings_segmented"]) == (
        10,
        1,
        4,
    )
    assert (body["town"]["name"], len(body["town"]["governments"])) == ("Testville", 3)
    assert (
        body["scope"]["level"],
        body["scope"]["city"],
        body["scope"]["state_code"],
    ) == ("city", "Testville", "AL")
    # Only the scope's own fields: how rows are matched is not served.
    assert set(body["scope"]) == set(dcc.JobClaimScope.model_fields)


def test_a_state_and_the_country_are_unchanged(get) -> None:
    assert dcc._where(build_scope("AL", None, None), None) == (
        " WHERE state_code = $1",
        ["AL"],
    )
    assert dcc._where(build_scope(None, None, None), None) == ("", [])
    for params in ({}, {"state": "AL"}, {"state": "AL", "town_id": " "}):
        conn = Conn()
        assert (
            get(conn, "/api/data-centers/comment-metrics", **params).json()["town"]
            is None
        )
        assert not any("ANY(" in sql for sql, _ in conn.calls)


def test_the_meetings_behind_a_bar_count_with_the_bars_own_filter(get) -> None:
    scope = _scope()
    bar_sql, _ = dcc.build_metric_queries(scope, 2026)["concerns"]
    where, where_params = dcc._where(scope, 2026)
    conn = Conn(answers={"AS meetings FROM": [{"speakers": 4, "meetings": 1}]})
    body = get(
        conn, "/api/data-centers/comment-meetings", concern="water_use", town_id=ID
    ).json()
    (totals_sql, totals_params), (page_sql, _) = conn.calls
    assert where in bar_sql and where in totals_sql and where in page_sql
    assert list(totals_params) == [*where_params, "water_use"]
    assert (body["total_speakers"], body["scope"]["city"]) == (4, "Testville")


# ── The quotes and the sides ─────────────────────────────────────────────────────────────────────────────────────────


def test_the_quotes_are_from_those_governments_only(get) -> None:
    conn = Conn()
    body = get(
        conn, "/api/meeting-quotes", topic="test-topic", state="GA", town_id=ID
    ).json()
    assert conn.calls == [(mq.TOPIC_SQL, (7, "AL", mq.TOPIC_QUOTES_DEFAULT, IDS))]
    assert "$4::text[] IS NULL OR d.jurisdiction_id = ANY($4::text[])" in mq.TOPIC_SQL
    assert (body["town"]["name"], body["state_code"], body["reason"]) == (
        "Testville",
        "AL",
        "no quotes yet",
    )


def test_the_sides_are_the_states_own_counts_held_to_those_governments(get) -> None:
    assert (
        tqr._TOWN_SIDED_SQL != tqr._SIDED_SQL
        and "state_code" not in tqr._TOWN_SIDED_SQL
    )
    assert "jurisdiction_id = ANY($2::text[])" in tqr._TOWN_SIDED_SQL
    row = {
        "proposition_slug": "test.site",
        "sided": 3,
        "divided": 1,
        "public_for": 1,
        "public_against": 1,
        "public_both": 1,
        "governments": 1,
    }
    totals = {
        "meetings_read": 5,
        "public_speakers_for": 7,
        "public_speakers_against": 8,
        "includes_openpublica": False,
    }
    conn = Conn(
        answers={
            "FROM topic_question WHERE": [SITE],
            "AS sided": [row],
            "AS meetings_read": totals,
        }
    )
    body = get(conn, "/api/topics/test-topic/town-sides", town_id=ID).json()
    assert body["available"] and (body["question"], body["question_label"]) == (
        "test.site",
        "allow it",
    )
    assert body["sided_by_question"] == {"test.site": 3}
    assert body["sides_by_question"]["test.site"] == {
        "public_for": 1,
        "public_against": 1,
        "public_both": 1,
        "governments": 1,
    }
    assert body["totals"] == totals and body["town"]["name"] == "Testville"
    assert conn.calls[1:] == [
        (tqr._TOWN_SIDED_SQL, (7, IDS)),
        (tqr._TOWN_TOTALS_SQL, (7, IDS, "test.site")),
    ]


def test_a_town_nobody_took_a_side_in_has_none(get) -> None:
    totals = {
        "meetings_read": 2,
        "public_speakers_for": 0,
        "public_speakers_against": 0,
        "includes_openpublica": False,
    }
    body = get(
        Conn(answers={"FROM topic_question WHERE": [SITE], "AS meetings_read": totals}),
        "/api/topics/test-topic/town-sides",
        town_id=ID,
    ).json()
    assert (
        body["question"],
        body["sided_by_question"],
        body["totals"]["meetings_read"],
    ) == ("all", {"test.site": 0}, 2)


def test_the_new_path_is_cached_as_the_readings_are() -> None:
    from api.main import response_cache_config

    readings, town = (
        response_cache_config.matches(f"/api/topics/test-topic/{p}")
        for p in ("question-readings", "town-sides")
    )
    assert readings == town
