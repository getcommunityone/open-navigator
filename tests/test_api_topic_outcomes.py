"""GET /api/topics/{topic}/outcomes (#1314): the chain from meeting to outcome."""
from __future__ import annotations

import asyncio
import os
from datetime import date
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api import topic_actions as ta
from api import topic_readings as readings
from api.routes import topic_outcomes as to


@pytest.fixture(autouse=True)
def _fresh_response_cache():
    """#3406: the routes reuse an answer for a minute; every test starts with an empty cache."""
    from api.ttl_cache import clear_ttl_cache

    clear_ttl_cache()
    yield
    clear_ttl_cache()


TOPIC_IDS = {"data-centers": 100001, "water-fluoridation": 100002, "guns": 100005}


def _public_row(against: int = 0, for_: int = 0, split: int = 0, silent: int = 0) -> dict:
    """caption-facts' own count row."""
    return {"public_against_meetings": against, "public_for_meetings": for_, "public_split_meetings": split,
            "public_silent_meetings": silent, "lean_meetings": against + for_ + split + silent}


def _acted(video_id: str, action: str, **over: Any) -> dict:
    return {"video_id": video_id, "state_code": "GA", "state": "Georgia", "jurisdiction_name": "Macon",
            "meeting_date": date(2026, 4, 1), "action": action, "outcome": action, "outcome_p": 0.9, "event_title": None,
            "video_url": None, **over}


class _Conn:
    """Answers by the SQL it is handed (matched on a marker), recording the calls; missing relations raise."""

    def __init__(self, answers: dict[str, list[dict]] | None = None, missing: tuple[str, ...] = ()):
        self.answers = answers or {}
        self.missing = missing
        self.calls: list[tuple[str, tuple]] = []

    async def fetch(self, sql: str, *args: Any):
        self.calls.append((sql, args))
        for table in self.missing:
            if table in sql:
                raise asyncpg.exceptions.UndefinedTableError(table)
        if sql is to._OUTCOME_COUNTS_SQL:
            if "outcome_counts" in self.answers:
                return self.answers["outcome_counts"]
            raise asyncpg.exceptions.UndefinedTableError("topic_outcome_count")
        if sql is to._MEETINGS_SQL or sql is to._MEETINGS_TRANSCRIPT_SQL or sql is to._MEETINGS_DC_SQL:
            return self.answers.get("meetings", [{"n": 0}])
        if sql is to._MEETINGS_EX_SQL:
            return self.answers.get("meetings_ex", [])
        if sql == to.public_examples_sql():
            return self.answers.get("lean_ex", [])
        if "AS public_against_meetings" in sql:
            return self.answers.get("lean", [_public_row()])
        if sql in (ta.actions_sql(True), ta.actions_sql(False)):
            return self.answers.get("actions", [])
        if sql is to._BILLS_SQL:
            return self.answers.get("bills", [])
        if sql is to._LINKS_SQL:
            return self.answers.get("links", [{"meetings": 0, "bills": 0}])
        if sql is to._LINKS_METHOD_SQL:
            return self.answers.get("link_methods", [])
        if sql is to._UPCOMING_SQL:
            return self.answers.get("upcoming", [{"n": 0}])
        if sql is to._PENDING_SQL:
            return self.answers.get("pending", [])
        if sql is to._COVER_LEAN_SQL:
            return self.answers.get("cover_lean", [{"covered": True}])
        if sql is to._COVER_BILLS_SQL:
            return self.answers.get("cover_bills", [{"covered": True}])
        if sql is to._COVER_UPCOMING_SQL:
            return self.answers.get("cover_upcoming", [{"covered": True}])
        return []

    async def fetchval(self, sql: str, *args: Any):
        assert sql is to._TOPIC_ID_SQL
        return TOPIC_IDS.get(args[0], 100145)


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *a):
        return False


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


def _get(monkeypatch, conn, path: str, params: dict | None = None) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    async def resolve(_conn, topic_id, requested, **_scope):
        """The question caption-facts would read; none for a topic the newer reading doesn't have."""
        if topic_id not in TOPIC_IDS.values():
            return None
        return readings.PropositionChoice(slug="all", propositions=())

    monkeypatch.setattr(to, "get_db_pool", pool)
    monkeypatch.setattr(readings, "resolve_proposition", resolve)
    app = FastAPI()
    app.include_router(to.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(path, params=params)

    return asyncio.run(go())


def test_chain_counts_and_examples(monkeypatch) -> None:
    conn = _Conn({
        "meetings": [{"n": 9}],
        "meetings_ex": [{"video_id": "v1", "event_title": "Council", "event_date": date(2026, 5, 1), "state_code": "GA",
                         "jurisdiction_name": "Macon", "video_url": "https://y/v1", "evidence_passage": "the <mark>fluoride</mark>"}],
        "lean": [_public_row(against=3, for_=2, split=1, silent=4)],
        "actions": [_acted("v2", "advanced"), _acted("v3", "advanced"), _acted("v4", "tabled_or_deferred")],
        "bills": [{"status": "pending", "n": 1}, {"status": "failed", "n": 2}],
        "links": [{"meetings": 2, "bills": 3}],
        "link_methods": [{"match_method": "transcript", "n": 3}, {"match_method": "decision", "n": 1}],
        "upcoming": [{"n": 1}],
        "pending": [{"total": 4}],
    })
    r = _get(monkeypatch, conn, "/api/topics/water-fluoridation/outcomes", {"state": "ga"})
    assert r.status_code == 200
    s = r.json()["steps"]
    assert r.json()["state"] == "Georgia"
    assert s["meetings"]["count"] == 9 and s["meetings"]["examples"][0]["detail"] == "the <mark>fluoride</mark>"
    assert s["public"]["count"] == 6 and s["public"]["silent"] == 4 and s["public"]["read"] == 10
    assert s["public"]["by_lean"] == {"opposed": 3, "mixed": 1, "supportive": 2}
    assert s["actions"]["count"] == 3 and s["actions"]["by_outcome"] == {"advanced": 2, "tabled": 1}
    assert s["actions"]["examples"][0]["url"] == "https://www.youtube.com/watch?v=v2"
    assert s["actions"]["examples"][0]["detail"] == "advanced"
    assert s["bills"]["count"] == 3 and s["bills"]["by_status"] == {"pending": 1, "failed": 2}
    assert s["linked_bills"]["count"] == 2 and s["linked_bills"]["bills"] == 3
    assert s["linked_bills"]["by_method"] == {"transcript": 3, "decision": 1}
    assert s["next"] == {"available": True, "count": 5, "examples": [], "upcoming": 1, "pending_bills": 4}
    # Every query got the same scope (by slug or by id); coverage checks take the topic alone.
    assert all(a[0] in ("water-fluoridation", 100002) and "GA" in a for _, a in conn.calls if len(a) > 1)


def test_public_step_is_caption_facts_own_count(monkeypatch) -> None:
    """#1705, #5615: the "public was against" figure differed between caption-facts and here, twice. The step now runs
    caption-facts' own query, for the question caption-facts picks, so there is no second definition to drift."""
    from api.routes import topic_caption_facts as tcf

    for topic, tid in (("data-centers", 100001), ("guns", 100005)):
        conn = _Conn({"lean": [_public_row(against=283, for_=14, split=44, silent=20)]})
        s = _get(monkeypatch, conn, f"/api/topics/{topic}/outcomes", {"state": "VA"}).json()["steps"]["public"]
        assert s["by_lean"] == {"opposed": 283, "supportive": 14, "mixed": 44}
        assert s["count"] == 341 and s["silent"] == 20 and s["read"] == 361
        sql, params = tcf.build_v4_lean_sql(tid, "VA", None, readings.TopicSide.public, "all")
        assert (sql, tuple(params)) in conn.calls
        assert not any("dc_outcome" in q and "AS public_against_meetings" in q for q, _ in conn.calls)


def test_public_city_is_matched_by_the_normalized_whole_name(monkeypatch) -> None:
    conn = _Conn()
    _get(monkeypatch, conn, "/api/topics/data-centers/outcomes", {"state": "VA", "city": "City of Ashburn"})
    pub = [a for sql, a in conn.calls if "AS public_against_meetings" in sql]
    assert pub and "VA" in pub[0] and "ashburn" in pub[0]


@pytest.mark.parametrize("topic", ["data-centers", "water-fluoridation"])
def test_every_city_step_uses_normalized_place_name(monkeypatch, topic: str) -> None:
    """#1719: meetings, public, actions, linked_bills, and upcoming must all match
    a prefixed city ("City of Ashburn") via place_name_sql and the normalized name."""
    conn = _Conn()
    r = _get(monkeypatch, conn, f"/api/topics/{topic}/outcomes", {"state": "VA", "city": "City of Ashburn"})
    assert r.status_code == 200
    assert r.json()["city"] == "City of Ashburn"

    city_calls = [(sql, args) for sql, args in conn.calls if "$3" in sql and "LIMIT $3" not in sql]
    # Expect all 10 city-scoped queries (meetings x2, public x2, actions, links x3, upcoming x2).
    assert len(city_calls) == 10
    for sql, args in city_calls:
        assert args[0] in (topic, TOPIC_IDS[topic]) and {"VA", "ashburn"} <= set(args), f"unexpected args {args} for {sql[:80]!r}"
        assert "lower(" in sql and "regexp_replace(" in sql, f"missing place_name_sql in {sql[:80]!r}"
        assert "lower(k.jurisdiction_name) = lower($3::text)" not in sql
        assert "lower(r.jurisdiction_name) = lower($3::text)" not in sql
        assert "lower(m.jurisdiction_name) = lower($3::text)" not in sql
        assert "lower(u.jurisdiction_name) = lower($3::text)" not in sql


def test_data_centers_reads_its_own_reading(monkeypatch) -> None:
    conn = _Conn({"actions": [_acted("a", "approved"), _acted("b", "approved"), _acted("c", "moratorium"), _acted("d", "denied")]})
    s = _get(monkeypatch, conn, "/api/topics/data-centers/outcomes").json()["steps"]
    assert s["actions"]["by_outcome"] == {"advanced": 2, "moratorium": 1, "blocked": 1}
    assert any("data_center_meeting_lean" in sql for sql, _ in conn.calls)
    assert not any("topic_meeting_lean" in sql for sql, _ in conn.calls)


def test_unpublished_relation_is_unavailable(monkeypatch) -> None:
    s = _get(monkeypatch, _Conn(missing=("meeting_bill_link", "topic_upcoming")), "/api/topics/guns/outcomes").json()["steps"]
    assert s["linked_bills"]["available"] is False and s["linked_bills"]["count"] == 0
    assert s["next"]["available"] is False
    assert s["meetings"]["available"] is True


def test_a_topic_no_mart_covers_is_not_available_not_zero(monkeypatch) -> None:
    """#2633: jobs-and-workforce has no lean, bill or upcoming rows: every step says unavailable, never a 0."""
    conn = _Conn({"meetings": [{"n": 34026}], "cover_lean": [{"covered": False}], "cover_bills": [{"covered": False}], "cover_upcoming": [{"covered": False}]})
    steps = _get(monkeypatch, conn, "/api/topics/jobs-and-workforce/outcomes").json()["steps"]
    for name in ("public", "actions", "bills", "linked_bills", "next"):
        assert steps[name]["available"] is False, name
        assert steps[name]["count"] == 0, name
    assert steps["meetings"]["available"] is True and steps["meetings"]["count"] == 34026


def test_a_covered_topic_with_a_true_zero_stays_available(monkeypatch) -> None:
    """#2633: the mart has the topic (elsewhere); this place has none: available, count 0."""
    steps = _get(monkeypatch, _Conn(), "/api/topics/fluoride/outcomes", {"state": "AL"}).json()["steps"]
    for name in ("public", "actions", "bills", "linked_bills", "next"):
        assert steps[name]["available"] is True, name
        assert steps[name]["count"] == 0, name


def test_bad_inputs(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(), "/api/topics/Bad Topic!/outcomes").status_code == 400
    assert _get(monkeypatch, _Conn(), "/api/topics/guns/outcomes", {"state": "Georgia"}).status_code == 400


# --- the live warehouse: each step equals its mart ------------------------------------------------------------------------

# The local warehouse (CLAUDE.md: localhost:5433), from the same variables the API reads; skipped when unreachable.
_DB = {
    "host": os.environ.get("TOPIC_TEST_DB_HOST", "localhost"),
    "port": int(os.environ.get("TOPIC_TEST_DB_PORT", "5433")),
    "user": os.environ.get("POSTGRES_USER", "postgres"),
    "password": os.environ.get("POSTGRES_PASSWORD", ""),
    "database": "open_navigator",
}


@pytest.mark.parametrize("topic,state", [("water-fluoridation", None), ("water-fluoridation", "GA"),
                                         ("data-centers", "VA"), ("data-centers", None)])
def test_live_counts_match_marts(monkeypatch, topic: str, state: str | None) -> None:
    async def run():
        try:
            pool = await asyncpg.create_pool(**_DB, min_size=1, max_size=2, timeout=3,
                                             server_settings={"search_path": "public"})
        except Exception:
            return None
        try:
            async with pool.acquire() as c:
                try:
                    tid = await c.fetchval("SELECT topic_id FROM civicsearch_topic WHERE query_id = $1", topic)
                    meetings = await c.fetchval(
                        "SELECT coalesce(sum(meetings), 0) FROM topic_meeting_year WHERE topic_id = $1 AND state_code IS NOT NULL"
                        " AND ($2::text IS NULL OR state_code = $2)", tid, state)
                    bills = await c.fetchval(
                        "SELECT count(*) FROM topic_legislation_bill WHERE topic_id = $1"
                        " AND ($2::text IS NULL OR state_code = $2)", tid, state)
                    links = await c.fetchval(
                        "SELECT count(DISTINCT m.meeting_key) FROM meeting_bill_link m WHERE ($2::text IS NULL OR m.state_code = $2)"
                        " AND EXISTS (SELECT 1 FROM topic_legislation_bill b WHERE b.topic_id = $1 AND b.bill_id = m.bill_uid)",
                        tid, state)
                except asyncpg.exceptions.UndefinedTableError:
                    return None

            async def get_pool():
                return pool

            monkeypatch.setattr(to, "get_db_pool", get_pool)
            app = FastAPI()
            app.include_router(to.router)
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
                r = await client.get(f"/api/topics/{topic}/outcomes", params={"state": state} if state else None)
            return (int(meetings), int(bills), int(links)), r.json()["steps"]
        finally:
            await pool.close()

    out = asyncio.run(run())
    if out is None:
        pytest.skip("local warehouse or the marts are not reachable")
    (meetings, bills, links), s = out
    assert s["meetings"]["count"] == meetings
    assert s["bills"]["count"] == bills
    assert s["linked_bills"]["count"] == links
    assert all("<mark>" in (e["detail"] or "") for e in s["linked_bills"]["examples"])


def test_public_examples_read_the_shared_reading() -> None:
    """Review of #1718: the public step's examples query had no test of its own. It must read the same rows the counts
    do (``v4_stance``), label an example by its side, and bind exactly the four arguments the route passes."""
    import re

    sql = to.public_examples_sql()
    assert readings.v4_stance_ctes(readings.TopicSide.public, "$4") in sql
    assert "s.stance AS label" in sql and "meeting_lean" not in sql
    assert set(re.findall(r"\$(\d+)", sql)) == {"1", "2", "3", "4"}


def test_outcome_examples_exclude_student_events() -> None:
    """#2030: outcome and public example lists filter out student-event videos before LIMIT."""
    from api.student_events import not_student_event

    assert not_student_event("k") in to.public_examples_sql()
    for dc in (False, True):
        assert not_student_event("a") in ta.actions_sql(dc)
    assert not_student_event("k", "meeting_title") in to._MEETINGS_DC_SQL
    assert not_student_event("k", "meeting_title") in to._MEETINGS_DC_EX_SQL


def test_outcomes_answer_is_reused_for_a_minute(monkeypatch) -> None:
    """#3406: a second identical call is served from the short cache (no new queries), same body."""
    conn = _Conn()
    a = _get(monkeypatch, conn, "/api/topics/data-centers/outcomes", {"state": "AL"})
    n = len(conn.calls)
    b = _get(monkeypatch, conn, "/api/topics/data-centers/outcomes", {"state": "AL"})
    assert a.status_code == b.status_code == 200
    assert a.json() == b.json()
    assert len(conn.calls) == n


def test_the_outcome_table_counts_every_topic_as_the_map_does() -> None:
    """Our numbers match (AGENTS.md, #5103): one source for the meetings step, the nation being the sum of the states."""
    from pathlib import Path

    sql = (Path(__file__).resolve().parents[1] / "dbt_project/models/marts/topic_outcome_count.sql").read_text()
    meetings = sql.split("state_meetings as (", 1)[1].split("-- 2. Public lean", 1)[0]
    assert "ref('topic_meeting_year')" in meetings and "data_center_meeting_mention" not in meetings
    assert "from state_meetings\n    group by topic_id" in meetings
    assert "k.state_code IS NOT NULL" in to._MEETINGS_SQL


def test_outcomes_meetings_reads_topic_meeting_year_and_falls_back(monkeypatch) -> None:
    """#3529: curated topics count meetings from pre-aggregated topic_meeting_year, falling back when absent."""
    assert "topic_meeting_year" in to._MEETINGS_SQL
    assert "topic_transcript_link" not in to._MEETINGS_SQL
    assert "topic_transcript_link" in to._MEETINGS_TRANSCRIPT_SQL

    conn_ok = _Conn({"meetings": [{"n": 99}]})
    res_ok = _get(monkeypatch, conn_ok, "/api/topics/access-to-health-care/outcomes")
    assert res_ok.status_code == 200
    assert res_ok.json()["steps"]["meetings"]["count"] == 99
    sqls_ok = [sql for sql, _ in conn_ok.calls]
    assert to._MEETINGS_SQL in sqls_ok
    assert to._MEETINGS_TRANSCRIPT_SQL not in sqls_ok

    from api.ttl_cache import clear_ttl_cache

    clear_ttl_cache()
    conn = _Conn({"meetings": [{"n": 42}]}, missing=("topic_meeting_year",))
    res = _get(monkeypatch, conn, "/api/topics/access-to-health-care/outcomes")
    assert res.status_code == 200
    assert res.json()["steps"]["meetings"]["count"] == 42
    sqls = [sql for sql, _ in conn.calls]
    assert to._MEETINGS_SQL in sqls
    assert to._MEETINGS_TRANSCRIPT_SQL in sqls


def test_outcomes_reads_precomputed_mart_for_national_and_state(monkeypatch) -> None:
    """#3533: national and state counts + coverage come from one query on topic_outcome_count; city stays live. #5615: its
    ``public_lean`` and ``official_action`` rows count the older reading, so those two steps never come from it."""
    mart_rows = [
        {"state_code": None, "step": "meetings", "label": "total", "n": 100},
        {"state_code": None, "step": "public_lean", "label": "against", "n": 10},
        {"state_code": None, "step": "public_lean", "label": "silent", "n": 20},
        {"state_code": None, "step": "official_action", "label": "advanced", "n": 5},
        {"state_code": None, "step": "bills", "label": "pending", "n": 7},
        {"state_code": None, "step": "links", "label": "meetings", "n": 3},
        {"state_code": None, "step": "links", "label": "bills", "n": 2},
        {"state_code": None, "step": "links", "label": "method:transcript", "n": 4},
        {"state_code": None, "step": "upcoming", "label": "upcoming", "n": 2},
        {"state_code": None, "step": "upcoming", "label": "pending_bills", "n": 6},
        {"state_code": None, "step": "upcoming", "label": "covered", "n": 1},
        # State AL has 0 upcoming items and 0 public_lean rows, yet stays available=True because nationally covered.
        {"state_code": "AL", "step": "meetings", "label": "total", "n": 12},
        {"state_code": "AL", "step": "bills", "label": "enacted", "n": 1},
    ]
    conn_nat = _Conn({"outcome_counts": mart_rows, "lean": [_public_row(against=4, silent=6)], "actions": [_acted("v", "blocked")]})
    res_nat = _get(monkeypatch, conn_nat, "/api/topics/water-fluoridation/outcomes")
    assert res_nat.status_code == 200
    steps = res_nat.json()["steps"]
    assert steps["meetings"]["count"] == 100
    assert steps["public"]["available"] is True
    assert steps["public"]["count"] == 4
    assert steps["public"]["read"] == 10
    assert steps["public"]["silent"] == 6
    assert steps["public"]["by_lean"] == {"opposed": 4}
    assert steps["actions"]["count"] == 1
    assert steps["actions"]["by_outcome"] == {"blocked": 1}
    assert steps["bills"]["count"] == 7
    assert steps["bills"]["by_status"] == {"pending": 7}
    assert steps["linked_bills"]["count"] == 3
    assert steps["linked_bills"]["bills"] == 2
    assert steps["linked_bills"]["by_method"] == {"transcript": 4}
    assert steps["next"]["upcoming"] == 2
    assert steps["next"]["pending_bills"] == 6
    assert steps["next"]["count"] == 8
    nat_sqls = [sql for sql, _ in conn_nat.calls]
    assert to._OUTCOME_COUNTS_SQL in nat_sqls
    assert to._MEETINGS_SQL not in nat_sqls
    assert to._BILLS_SQL not in nat_sqls
    assert to._LINKS_SQL not in nat_sqls

    # State scope: only 1 count query + meetings_ex + bills_ex (0-count legs skip example queries).
    conn_al = _Conn({"outcome_counts": mart_rows})
    res_al = _get(monkeypatch, conn_al, "/api/topics/water-fluoridation/outcomes", {"state": "AL"})
    assert res_al.status_code == 200
    al_steps = res_al.json()["steps"]
    assert al_steps["meetings"]["count"] == 12
    assert al_steps["public"]["available"] is True
    assert al_steps["public"]["count"] == 0
    assert al_steps["bills"]["by_status"] == {"enacted": 1}
    assert al_steps["next"]["available"] is True
    assert al_steps["next"]["count"] == 0
    al_sqls = [sql for sql, _ in conn_al.calls]
    assert al_sqls.count(to._OUTCOME_COUNTS_SQL) == 1
    assert to._LINKS_EX_SQL not in al_sqls
    assert to._UPCOMING_EX_SQL not in al_sqls

    # City scope bypasses topic_outcome_count and runs live queries.
    conn_city = _Conn({"outcome_counts": mart_rows, "meetings": [{"n": 4}]})
    res_city = _get(monkeypatch, conn_city, "/api/topics/water-fluoridation/outcomes", {"state": "AL", "city": "Auburn"})
    assert res_city.status_code == 200
    assert res_city.json()["steps"]["meetings"]["count"] == 4
    city_sqls = [sql for sql, _ in conn_city.calls]
    assert to._OUTCOME_COUNTS_SQL not in city_sqls
    assert to._MEETINGS_SQL in city_sqls


def test_upcoming_coverage_counts_every_curated_topic_2672() -> None:
    """A curated topic with no topic_upcoming rows is covered once the table is built (#2672)."""
    sql = to._COVER_UPCOMING_SQL
    assert "EXISTS (SELECT 1 FROM topic_upcoming)" in sql
    assert "FROM civicsearch_topic t" in sql and "t.source = 'curated'" in sql


class _SlowConn(_Conn):
    """A _Conn whose every query waits on a shared barrier-like clock, counting how many run at once."""

    def __init__(self, *a: Any, **k: Any):
        super().__init__(*a, **k)
        self.active = 0
        self.peak = 0

    async def fetch(self, sql: str, *args: Any):
        self.active += 1
        self.peak = max(self.peak, self.active)
        try:
            await asyncio.sleep(0.01)
            return await super().fetch(sql, *args)
        finally:
            self.active -= 1


def test_outcomes_steps_run_concurrently_within_the_cap(monkeypatch) -> None:
    """#3408: the steps' independent queries overlap (no longer one after another), never more than the cap at once."""
    conn = _SlowConn({"meetings": [{"n": 3}], "links": [{"meetings": 1, "bills": 1}]})
    r = _get(monkeypatch, conn, "/api/topics/water-fluoridation/outcomes", {"state": "GA"})
    assert r.status_code == 200
    assert r.json()["steps"]["meetings"]["count"] == 3
    assert r.json()["steps"]["linked_bills"]["count"] == 1
    assert 1 < conn.peak <= to.OUTCOMES_CONCURRENCY
    # Every live query still ran: the counts, the examples and the three coverage checks.
    assert sum(1 for s, _ in conn.calls if s is to._COVER_BILLS_SQL) == 1
    assert sum(1 for s, _ in conn.calls if s is to._PENDING_SQL) == 1


def test_outcomes_mart_path_fetches_examples_concurrently(monkeypatch) -> None:
    """#3408: on the mart path the example queries overlap too, and an empty step asks for no examples."""
    rows = [
        {"state_code": None, "step": "meetings", "label": "total", "n": 5},
        {"state_code": None, "step": "links", "label": "meetings", "n": 2},
        {"state_code": None, "step": "links", "label": "bills", "n": 1},
        {"state_code": None, "step": "upcoming", "label": "upcoming", "n": 1},
    ]
    conn = _SlowConn({"outcome_counts": rows})
    r = _get(monkeypatch, conn, "/api/topics/water-fluoridation/outcomes")
    assert r.status_code == 200
    assert r.json()["steps"]["meetings"]["count"] == 5
    assert conn.peak > 1
    assert not any(s is to._BILLS_EX_SQL for s, _ in conn.calls)
