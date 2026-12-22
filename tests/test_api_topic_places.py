"""GET /api/topics/{topic_id}/places (#1349): a topic's meetings per government in one state, for the county map.

The DB layer is mocked; the rows are test stand-ins shaped like topic_place_meeting, not warehouse figures. A last
test reads the local warehouse, when it is reachable, and checks the mart's sums against topic_transcript_link.
"""

from __future__ import annotations

import asyncio
import os
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import topics

PATH = "/api/topics/{}/places"


def _row(jid: str, kind: str, meetings: int, against: int = 0, forr: int = 0, split: int = 0, silent: int = 0, **kw: Any):
    return {
        "jurisdiction_id": jid,
        "jurisdiction_name": kw.get("name", jid),
        "jurisdiction_type": kind,
        "geoid": kw.get("geoid"),
        "latitude": kw.get("lat"),
        "longitude": kw.get("lon"),
        "meetings": meetings,
        "lean_meetings": against + forr + split + silent,
        "public_against_meetings": against,
        "public_for_meetings": forr,
        "no_side_meetings": split,
        "silent_meetings": silent,
        "disagreement_meetings": kw.get("disagree", 0),
    }


ROWS = [
    _row("c1", "city", 9, against=1, silent=8, lat=30.5, lon=-87.9),
    _row("k1", "county", 2, geoid="01073", split=1, silent=1),
    _row("c2", "city", 1, lat=33.2, lon=-87.5),
]


class _Conn:
    def __init__(
        self,
        total: int,
        rows: list[dict[str, Any]] | None,
        error: bool = False,
        yoy_missing: bool = False,
        lean_missing: bool = False,
    ):
        self.total, self.rows, self.error = total, rows, error
        self.yoy_missing, self.lean_missing = yoy_missing, lean_missing
        self.calls: list[str] = []
        self.crosswalk: list[dict[str, Any]] = []
        self.comments: list[dict[str, Any]] | None = []  # None = topic_place_comment missing

    async def fetchval(self, sql: str, *params: Any):
        self.calls.append(sql)
        if "topic_meeting_year" in sql:
            if self.yoy_missing:
                raise asyncpg.exceptions.UndefinedTableError('relation "topic_meeting_year" does not exist')
            return self.total
        assert "topic_transcript_link" in sql
        return self.total

    async def fetch(self, sql: str, *params: Any):
        self.calls.append(sql)
        if "jurisdiction_county_crosswalk" in sql:
            return self.crosswalk
        if "topic_place_comment" in sql:
            if self.comments is None:
                raise asyncpg.exceptions.UndefinedTableError('relation "topic_place_comment" does not exist')
            return self.comments
        if "SELECT DISTINCT proposition_slug" in sql:
            return []  # no v4 readings: the v1 path
        if "topic_place_meeting" in sql:
            if self.error or self.lean_missing:
                raise asyncpg.exceptions.UndefinedTableError('relation "topic_place_meeting" does not exist')
            return self.rows or []
        if "topic_meeting_year" in sql:
            if self.error:
                raise asyncpg.exceptions.UndefinedTableError('relation "jurisdictions" does not exist')
            return self.rows or []
        return self.rows or []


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


@pytest.fixture(autouse=True)
def _no_places_cache(monkeypatch):
    """Each test reads its own mocked warehouse: start with the in-process places cache empty (#2539)."""
    topics._places_cache.clear()
    monkeypatch.setenv("TOPIC_PLACES_CACHE_TTL_S", "0")
    yield
    topics._places_cache.clear()


@pytest.fixture
def get(monkeypatch):
    def _get(conn: _Conn, topic_id: int, params: dict[str, Any]) -> httpx.Response:
        async def pool():
            return _Pool(conn)

        monkeypatch.setattr(topics, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(topics.router)

        async def go():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.get(PATH.format(topic_id), params=params)

        return asyncio.run(go())

    return _get


def test_place_counts_sum_to_total_minus_unplaced(get):
    r = get(_Conn(15, ROWS), 100002, {"state": "al"})
    assert r.status_code == 200
    body = r.json()
    assert body["state_code"] == "AL" and body["available"] is True
    assert body["total_meetings"] == 15
    assert sum(p["meetings"] for p in body["by_place"]) == body["total_meetings"] - body["unplaced_meetings"]
    assert body["unplaced_meetings"] == 3


def test_ai_reading_is_carried_as_meetings_in_the_map_shape(get):
    body = get(_Conn(12, ROWS), 100002, {"state": "AL"}).json()
    c1 = body["by_place"][0]
    assert c1["speakers_against"] == 1 and c1["speakers_for"] == 0 and c1["silent_meetings"] == 8
    assert c1["latitude"] == 30.5 and c1["longitude"] == -87.9
    k1 = body["by_place"][1]
    assert k1["jurisdiction_type"] == "county" and k1["geoid"] == "01073" and k1["speakers_neutral"] == 1
    assert all(p["speakers_question"] == 0 for p in body["by_place"])


def test_missing_mart_keeps_the_outline_not_an_error(get):
    body = get(_Conn(7, None, error=True), 100002, {"state": "AL"}).json()
    assert body["available"] is False and body["by_place"] == [] and body["unplaced_meetings"] == 7


def test_missing_lean_mart_still_serves_yoy_places(get):
    """When topic_place_meeting is absent, /places still draws places from topic_meeting_year + jurisdictions (#1449)."""
    conn = _Conn(15, ROWS, lean_missing=True)
    body = get(conn, 109, {"state": "GA"}).json()
    assert body["available"] is True and body["total_meetings"] == 15 and len(body["by_place"]) == 3
    assert any("topic_meeting_year" in s and "topic_place_meeting" not in s for s in conn.calls)


def test_missing_topic_mart_keeps_v4_stances_and_recorded_meetings():
    conn = _Conn(15, ROWS, lean_missing=True)
    total, rows = asyncio.run(
        topics._fetch_topic_places(conn, 100001, "GA", topics.TopicSide.public, "p1", with_recorded=True)
    )
    assert total == 15 and rows == ROWS
    assert "topic_place_meeting" in conn.calls[1] and "topic_place_meeting" not in conn.calls[2]
    assert "proposition_meeting_reading" in conn.calls[2] and "recorded_meeting_year" in conn.calls[2]


def test_fallback_to_transcript_link_when_yoy_mart_missing(get):
    conn = _Conn(12, ROWS, yoy_missing=True)
    body = get(conn, 100002, {"state": "AL"}).json()
    assert body["available"] is True and body["total_meetings"] == 12
    assert any("topic_transcript_link" in s for s in conn.calls)


def test_fallback_to_transcript_link_when_yoy_returns_zero(get):
    """When topic_meeting_year has 0 rows for a newly promoted topic, /places falls back to topic_transcript_link +
    topic_place_meeting just like /states does (#1449)."""

    class _ZeroYoyConn(_Conn):
        async def fetchval(self, sql: str, *params: Any):
            self.calls.append(sql)
            if "topic_meeting_year" in sql:
                return 0
            assert "topic_transcript_link" in sql
            return self.total

    conn = _ZeroYoyConn(12, ROWS)
    body = get(conn, 100103, {"state": "AL"}).json()
    assert body["available"] is True and body["total_meetings"] == 12 and len(body["by_place"]) == 3
    assert any("topic_transcript_link" in s for s in conn.calls)


def test_state_is_required(get):
    assert get(_Conn(0, []), 100002, {}).status_code == 422


def test_yoy_states_and_places_read_the_same_source_and_agree(monkeypatch):
    """#1449: /api/topics/yoy, /api/topics/{id}/states, and /api/topics/{id}/places all count from topic_meeting_year
    so a place's map and headline agree for both curated topics and CivicSearch themes."""
    from api import topic_registry

    # The stand-in topic (fire-and-ems) is not in the first-release activation list (#2100).
    monkeypatch.setattr(topic_registry, "ACTIVE_CURATED", None)
    from datetime import date

    from api.routes import topic_yoy

    # Simulated topic_meeting_year data for topic 100015 (fire-and-ems) in FL:
    # 2025: 22 meetings; 2026: 32 meetings -> 54 total across two Florida places.
    class _ParityConn:
        def __init__(self) -> None:
            self.queries: list[str] = []

        async def fetchval(self, sql: str, *params: Any):
            self.queries.append(sql)
            assert "topic_meeting_year" in sql
            return 54

        async def fetch(self, sql: str, *params: Any):
            self.queries.append(sql)
            if "recorded_meeting_year" in sql and "GROUP BY r.state_code" in sql:
                return [{"state_code": "FL", "recorded_meetings": 900}]  # #3202: the state's denominator
            if "recorded_meeting_year" in sql and "j_cand" not in sql:
                return [
                    {
                        "topic_id": 100015,
                        "slug": "fire-and-ems",
                        "name": "Fire and EMS",
                        "source": "curated",
                        "has_story": False,
                        "meetings_a": 22,
                        "meetings_b": 32,
                        "recorded_a": 500,
                        "recorded_b": 600,
                        "share_a": 22 / 500,
                        "share_b": 32 / 600,
                        "through": date(2026, 11, 20),
                    }
                ]
            if "meeting_speaker_topic_side" in sql:
                return []
            if "FROM topic_meeting_year m" in sql and "GROUP BY m.state_code" in sql:
                return [{"state_code": "FL", "state": "Florida", "meetings": 54}]
            if "FROM topic_meeting_year m" in sql and "j_cand" in sql:
                return [
                    _row("duval_12031", "county", 26, name="Duval County", geoid="12031"),
                    _row("orlando_1253000", "city", 28, name="Orlando", lat=28.54, lon=-81.38),
                ]
            return []

    conn = _ParityConn()

    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(topics, "get_db_pool", pool)
    monkeypatch.setattr(topic_yoy, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(topic_yoy.router)
    app.include_router(topics.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            r_yoy = await c.get("/api/topics/yoy", params={"state": "FL"})
            r_states = await c.get("/api/topics/100015/states", params={"state": "FL"})
            r_places = await c.get("/api/topics/100015/places", params={"state": "FL"})
            return r_yoy.json(), r_states.json(), r_places.json()

    yoy_body, states_body, places_body = asyncio.run(go())
    yoy_topic = next(t for t in yoy_body["topics"] if t["topic_id"] == 100015)
    yoy_sum = yoy_topic["meetings_a"] + yoy_topic["meetings_b"]
    state_count = states_body["states"][0]["meetings"]
    placed_sum = sum(p["meetings"] for p in places_body["by_place"]) + places_body["unplaced_meetings"]
    assert state_count == places_body["total_meetings"] == placed_sum == yoy_sum == 54
    assert any("topic_meeting_year" in q for q in conn.queries)


def _dsn() -> str | None:
    return os.environ.get("OPEN_NAVIGATOR_DATABASE_URL")


@pytest.mark.skipif(not _dsn(), reason="local warehouse not configured")
def test_warehouse_yoy_states_and_places_agree_for_curated_and_theme():
    """Against the real warehouse (#1449): for fire-and-ems (FL), stormwater-management (GA),
    guns (MA — checks city vs town tie-breaking), and backyard-chickens (AL — checks yoy=0 fallback),
    /states and /places agree, placed + unplaced == total, and total >= yoy (meetings_a + meetings_b)."""
    from datetime import date

    from api.routes import topic_yoy

    async def go():
        try:
            conn = await asyncpg.connect(_dsn(), timeout=5)
        except Exception as e:  # noqa: BLE001
            pytest.skip(f"warehouse unreachable: {e}")
        try:
            yb = date.today().year
            ya = yb - 1
            for tid, st in ((100015, "FL"), (109, "GA"), (100005, "MA"), (100103, "AL")):
                yoy_sql, yoy_params = topic_yoy.yoy_sql(topic_yoy.build_scope(st, None), ya, yb)
                yoy_rows = await conn.fetch(yoy_sql, *yoy_params)
                yoy_row = next((r for r in yoy_rows if int(r["topic_id"]) == tid), None)
                yoy_2yr = int(yoy_row["meetings_a"]) + int(yoy_row["meetings_b"]) if yoy_row else 0

                states_rows = await topics._fetch_topic_state_counts(conn, tid, st)
                state_total = sum(int(r["meetings"]) for r in states_rows)
                total, place_rows = await topics._fetch_topic_places(conn, tid, st)
                shaped = topics.shape_topic_places(tid, st, total, place_rows)

                assert state_total > 0, (tid, st)
                assert shaped.total_meetings == state_total, (tid, st, shaped.total_meetings, state_total)
                assert shaped.total_meetings >= yoy_2yr, (tid, st, shaped.total_meetings, yoy_2yr)
                assert len(shaped.by_place) > 0, (tid, st)
                if yoy_2yr > 0:
                    assert sum(p.meetings for p in shaped.by_place) + shaped.unplaced_meetings == state_total
                if (tid, st) == (100005, "MA"):
                    boston = next((p for p in shaped.by_place if p.jurisdiction_id == "boston_2507000"), None)
                    assert boston is not None and boston.lean_meetings > 0, shaped.by_place[:5]
        finally:
            await conn.close()

    asyncio.run(go())


@pytest.mark.skipif(not _dsn(), reason="local warehouse not configured")
def test_warehouse_place_sums_never_exceed_the_state_totals():
    """#2926: placed meetings for a topic and state never exceed ``topic_meeting_year``.

    ``topic_transcript_link`` is the wrong total. Data-center meetings are counted from
    ``data_center_meeting_mention`` into the year mart, so a place sum can sit above the
    link count and still be inside the year mart. The map's state total is the year mart.
    """

    async def go():
        try:
            conn = await asyncpg.connect(_dsn(), timeout=5)
        except Exception as e:  # noqa: BLE001
            pytest.skip(f"warehouse unreachable: {e}")
        try:
            try:
                rows = await conn.fetch(
                    """
                    WITH y AS (
                        SELECT topic_id, state_code, coalesce(sum(meetings), 0)::int AS total
                        FROM public.topic_meeting_year
                        WHERE state_code IS NOT NULL
                        GROUP BY 1, 2
                    ),
                    p AS (
                        SELECT topic_id, state_code, coalesce(sum(meetings), 0)::int AS placed
                        FROM public.topic_place_meeting
                        WHERE state_code IS NOT NULL
                        GROUP BY 1, 2
                    )
                    SELECT p.topic_id, p.state_code, coalesce(y.total, 0) AS total, p.placed
                    FROM p
                    LEFT JOIN y USING (topic_id, state_code)
                    """
                )
            except asyncpg.exceptions.UndefinedTableError:
                pytest.skip("topic_place_meeting not built in this warehouse")
        finally:
            await conn.close()
        return rows

    rows = asyncio.run(go())
    assert rows
    for r in rows:
        assert 0 <= r["placed"] <= r["total"], dict(r)


def test_towns_roll_up_to_their_county_from_the_crosswalk(get):
    """#2916: a city or town carries its county's geoid (crosswalk), a county its own; a school district, and a place the
    crosswalk lacks, carry none. Real counts are never moved: the map sums each county's places."""
    rows = [
        _row("c1", "city", 9, geoid="0177256", lat=33.2, lon=-87.5),
        _row("k1", "county", 2, geoid="01125"),
        _row("s1", "school_district", 4, geoid="0103360", lat=33.2, lon=-87.5),
        _row("c3", "city", 1, geoid="0100001", lat=30.5, lon=-87.9),
    ]
    conn = _Conn(16, rows)
    conn.crosswalk = [{"geoid": "0177256", "county_fips": "01125"}]
    by = {p["jurisdiction_id"]: p for p in get(conn, 100002, {"state": "AL"}).json()["by_place"]}
    assert by["c1"]["county_geoid"] == "01125" and by["k1"]["county_geoid"] == "01125"
    assert by["s1"]["county_geoid"] is None and by["c3"]["county_geoid"] is None
    rolled: dict[str, int] = {}
    for p in by.values():
        if p["county_geoid"]:
            rolled[p["county_geoid"]] = rolled.get(p["county_geoid"], 0) + p["meetings"]
    assert rolled == {"01125": 11}


def _comment(jid: str, meetings: int, forr: int, against: int, question: int, neutral: int) -> dict[str, Any]:
    return {
        "jurisdiction_id": jid, "meetings_with_public_comment": meetings,
        "comments": forr + against + question + neutral, "comments_for": forr, "comments_against": against,
        "comments_question": question, "comments_neutral": neutral,
    }


def test_public_comment_counts_ride_on_each_place_2961(get):
    conn = _Conn(12, ROWS)
    conn.comments = [_comment("c1", 3, forr=2, against=5, question=4, neutral=1)]
    body = get(conn, 100144, {"state": "AL"}).json()
    c1 = next(p for p in body["by_place"] if p["jurisdiction_id"] == "c1")
    assert (c1["comments_for"], c1["comments_against"], c1["comments_question"], c1["comments_neutral"]) == (2, 5, 4, 1)
    assert c1["comments"] == 12 and c1["meetings_with_public_comment"] == 3
    # A place nobody commented at carries zeros, never a guess.
    k1 = next(p for p in body["by_place"] if p["jurisdiction_id"] == "k1")
    assert k1["comments"] == 0 and k1["comments_question"] == 0


def test_missing_comment_mart_keeps_the_meetings_map_2961(get):
    conn = _Conn(12, ROWS)
    conn.comments = None
    r = get(conn, 100144, {"state": "AL"})
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True and all(p["comments"] == 0 for p in body["by_place"])
    assert sum(p["meetings"] for p in body["by_place"]) == 12


# --- #3202: the share's denominator (recorded meetings per government, and per state). Stand-in rows, not warehouse figures.


class _RecordedConn(_Conn):
    """The places query with recorded meetings: every row carries recorded_meetings; a government with none on the topic
    comes back with meetings 0. ``recorded_missing`` makes recorded_meeting_year unreadable."""

    def __init__(self, total: int, rows: list[dict[str, Any]], recorded_missing: bool = False):
        super().__init__(total, rows)
        self.recorded_missing = recorded_missing

    async def fetch(self, sql: str, *params: Any):
        if "recorded_meeting_year" in sql:
            self.calls.append(sql)
            if self.recorded_missing:
                raise asyncpg.exceptions.UndefinedTableError('relation "recorded_meeting_year" does not exist')
            return self.rows or []
        return await super().fetch(sql, *params)


def test_places_carry_recorded_meetings_and_every_recorded_government_3202(get):
    rows = [
        {**_row("c1", "city", 9, geoid="0177256", lat=33.2, lon=-87.5), "recorded_meetings": 120},
        {**_row("k1", "county", 2, geoid="01125"), "recorded_meetings": 40},
        # Recorded meetings, none on the topic: in the denominator, never a place on the map.
        {**_row("c9", "city", 0, geoid="0100009", lat=33.1, lon=-87.4), "recorded_meetings": 60},
    ]
    conn = _RecordedConn(11, rows)
    conn.crosswalk = [{"geoid": "0177256", "county_fips": "01125"}, {"geoid": "0100009", "county_fips": "01125"}]
    body = get(conn, 100145, {"state": "AL"}).json()
    assert [p["jurisdiction_id"] for p in body["by_place"]] == ["c1", "k1"]
    assert {p["jurisdiction_id"]: p["recorded_meetings"] for p in body["by_place"]} == {"c1": 120, "k1": 40}
    rec = {r["jurisdiction_id"]: r for r in body["recorded_places"]}
    assert set(rec) == {"c1", "k1", "c9"}
    assert rec["c9"]["meetings"] == 0 and rec["c9"]["recorded_meetings"] == 60 and rec["c9"]["county_geoid"] == "01125"
    # Numerator and denominator are the same governments: the county's share is 11 / 220.
    assert sum(r["meetings"] for r in rec.values()) == 11 and sum(r["recorded_meetings"] for r in rec.values()) == 220
    assert body["unplaced_meetings"] == 0
    assert any("recorded_meeting_year" in s for s in conn.calls)


def test_missing_recorded_mart_serves_places_without_a_share_3202(get):
    conn = _RecordedConn(12, ROWS, recorded_missing=True)
    body = get(conn, 100145, {"state": "AL"}).json()
    assert body["available"] is True and len(body["by_place"]) == 3
    assert body["recorded_places"] is None and all(p["recorded_meetings"] is None for p in body["by_place"])


def test_states_carry_recorded_meetings_only_from_topic_meeting_year_3202(monkeypatch):
    class _StatesConn:
        def __init__(self, yoy: bool):
            self.yoy = yoy

        async def fetch(self, sql: str, *params: Any):
            if "recorded_meeting_year" in sql:
                return [{"state_code": "AL", "recorded_meetings": 10388}, {"state_code": "CA", "recorded_meetings": 42832}]
            if "topic_meeting_year" in sql:
                return [{"state_code": "AL", "state": "Alabama", "meetings": 479, "from_topic_meeting_year": True}] if self.yoy else []
            if "topic_transcript_link" in sql:
                return [{"state_code": "AL", "state": "Alabama", "meetings": 470}]
            return []

    def run(conn: Any) -> dict[str, Any]:
        async def pool():
            return _Pool(conn)

        monkeypatch.setattr(topics, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(topics.router)

        async def go():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.get("/api/topics/100145/states", params={"quotes_per_state": 0})

        r = asyncio.run(go())
        assert r.status_code == 200, r.text
        return r.json()

    assert run(_StatesConn(True))["states"] == [{"state_code": "AL", "state": "Alabama", "meetings": 479, "recorded_meetings": 10388}]
    # A fallback count from another catalog is never divided by recorded_meeting_year.
    assert run(_StatesConn(False))["states"][0]["recorded_meetings"] is None


def test_places_answer_is_cached_per_topic_state_side_2539(get, monkeypatch):
    topics._places_cache.clear()
    monkeypatch.setenv("TOPIC_PLACES_CACHE_TTL_S", "900")
    conn = _Conn(total=12, rows=ROWS)
    first = get(conn, 100, {"state": "AL"})
    n = len(conn.calls)
    assert first.status_code == 200 and n > 0
    again = get(conn, 100, {"state": "al"})
    assert again.json() == first.json()
    assert len(conn.calls) == n, "a repeat must not read the warehouse"
    get(conn, 100, {"state": "AL", "side": "council"})
    assert len(topics._places_cache) == 2, "another side is its own entry"
    topics._places_cache.clear()


def test_places_cache_off_and_never_keeps_an_unavailable_outline_2539(get, monkeypatch):
    topics._places_cache.clear()
    monkeypatch.setenv("TOPIC_PLACES_CACHE_TTL_S", "0")
    conn = _Conn(total=12, rows=ROWS)
    get(conn, 100, {"state": "AL"})
    assert not topics._places_cache
    monkeypatch.setenv("TOPIC_PLACES_CACHE_TTL_S", "900")
    get(_Conn(total=12, rows=None, error=True), 101, {"state": "AL"})
    assert not topics._places_cache


def test_places_reads_run_at_once_not_in_a_row_2539(monkeypatch):
    topics._places_cache.clear()
    monkeypatch.setenv("TOPIC_PLACES_CACHE_TTL_S", "0")
    live = {"now": 0, "peak": 0}

    class _Slow(_Conn):
        async def fetchval(self, sql, *p):
            live["now"] += 1
            live["peak"] = max(live["peak"], live["now"])
            await asyncio.sleep(0.05)
            live["now"] -= 1
            return await super().fetchval(sql, *p)

        async def fetch(self, sql, *p):
            live["now"] += 1
            live["peak"] = max(live["peak"], live["now"])
            await asyncio.sleep(0.05)
            live["now"] -= 1
            return await super().fetch(sql, *p)

    async def pool():
        return _Pool(_Slow(total=12, rows=ROWS))

    monkeypatch.setattr(topics, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(topics.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(PATH.format(100), params={"state": "AL"})

    assert asyncio.run(go()).status_code == 200
    assert live["peak"] >= 2


def test_topic_places_reports_youtube_and_openpublica_comment_counts_2982(get):
    conn = _Conn(total=12, rows=ROWS)
    conn.comments = [
        {
            "jurisdiction_id": ROWS[0]["jurisdiction_id"],
            "meetings_with_public_comment": 3,
            "comments": 5,
            "youtube_comments": 2,
            "openpublica_comments": 3,
            "comments_for": 2,
            "comments_against": 1,
            "comments_question": 1,
            "comments_neutral": 1,
        }
    ]
    r = get(conn, 100, {"state": "AL"})
    assert r.status_code == 200
    place = next(p for p in r.json()["by_place"] if p["jurisdiction_id"] == ROWS[0]["jurisdiction_id"])
    assert place["comments"] == 5
    assert place["youtube_comments"] == 2
    assert place["openpublica_comments"] == 3
    assert place["comments_question"] == 1


def test_topic_places_falls_back_when_source_split_columns_missing_2982(get):
    class _LegacyCommentConn(_Conn):
        async def fetch(self, sql: str, *params: Any):
            if "youtube_comments" in sql:
                raise asyncpg.exceptions.UndefinedColumnError('column "youtube_comments" does not exist')
            return await super().fetch(sql, *params)

    conn = _LegacyCommentConn(total=12, rows=ROWS)
    conn.comments = [
        {
            "jurisdiction_id": ROWS[0]["jurisdiction_id"],
            "meetings_with_public_comment": 1,
            "comments": 2,
            "comments_for": 1,
            "comments_against": 1,
            "comments_question": 0,
            "comments_neutral": 0,
        }
    ]
    r = get(conn, 100, {"state": "AL"})
    assert r.status_code == 200
    place = next(p for p in r.json()["by_place"] if p["jurisdiction_id"] == ROWS[0]["jurisdiction_id"])
    assert place["comments"] == 2
    assert place["youtube_comments"] == 0
    assert place["openpublica_comments"] == 0
