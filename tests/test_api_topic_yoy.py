"""GET /api/topics/yoy (#1343, #1361): every major meeting topic, last full year against this year to date."""
from __future__ import annotations

import asyncio
import os
from datetime import date
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api import topic_registry
from api.routes import topic_yoy as ty
from api.routes.topic_timeline import build_scope


@pytest.fixture(autouse=True)
def _every_curated_topic_active(monkeypatch):
    # These tests use curated stand-ins that are not in the first-release activation list (#2100).
    monkeypatch.setattr(topic_registry, "ACTIVE_CURATED", None)


class _Conn:
    def __init__(self, rows: list[dict[str, Any]]):
        self.rows = rows
        self.canonical: str | None = None
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return self.rows

    async def fetchval(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return self.canonical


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


def _get(monkeypatch, pool_factory, params: dict | None = None) -> httpx.Response:
    monkeypatch.setattr(ty, "get_db_pool", pool_factory)
    app = FastAPI()
    app.include_router(ty.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/topics/yoy", params=params)

    return asyncio.run(go())


def _row(
    tid: int,
    slug: str,
    ma: int,
    mb: int,
    ra: int = 1000,
    rb: int = 1200,
    through=date(2026, 11, 23),
    source: str = "curated",
    has_story: bool = True,
) -> dict:
    return {
        "topic_id": tid, "slug": slug, "name": slug.replace("-", " ").capitalize(),
        "source": source, "has_story": has_story,
        "meetings_a": ma, "meetings_b": mb,
        "recorded_a": ra, "recorded_b": rb, "share_a": round(ma / ra, 6) if ra else None,
        "share_b": round(mb / rb, 6) if rb else None, "through": through,
    }


def test_rows_years_as_strings_thresholds_and_partial_year(monkeypatch) -> None:
    conn = _Conn([
        _row(100001, "data-centers", 146, 976),
        _row(100002, "water-fluoridation", 4, 82),
        _row(100007, "violent-crime", 0, 0, has_story=False),
        _row(83, "affordable-housing", 328, 552, source="civicsearch", has_story=False),
    ])

    async def pool():
        return _Pool(conn)

    r = _get(monkeypatch, pool)
    assert r.status_code == 200
    body = r.json()
    yb = str(date.today().year)
    assert body["year_b"] == yb and body["year_a"] == str(int(yb) - 1)
    assert body["year_b_through"] == "2026-11-23" and body["year_b_partial"] is True
    assert body["scope"]["level"] == "national"
    assert body["min_meetings"] == 5
    by = {t["slug"]: t for t in body["topics"]}
    assert by["data-centers"]["comparable"] is True
    assert by["data-centers"]["source"] == "curated"
    assert by["data-centers"]["has_story"] is True
    assert by["data-centers"]["share_b"] == round(976 / 1200, 6)
    # CivicSearch theme 83 merged into the curated affordable-housing topic (#1851): never a yoy row of its own.
    assert "affordable-housing" not in by
    # Fewer than 5 meetings in either year: listed, never compared.
    assert by["water-fluoridation"]["comparable"] is False
    assert by["violent-crime"]["comparable"] is False
    assert all(isinstance(t["year_a"], str) for t in body["topics"])


def test_yoy_sql_checks_has_story_via_exists_not_distinct_scan() -> None:
    """#3479: avoid a full parallel seq scan of topic_transcript_link just to compute has_story."""
    sql, _ = ty.yoy_sql(build_scope(None, None), 2025, 2026)
    assert "EXISTS (SELECT 1 FROM topic_transcript_link l WHERE l.topic_id = c.topic_id)" in sql
    assert "SELECT DISTINCT topic_id FROM topic_transcript_link" not in sql


def test_scope_params_reach_every_leg(monkeypatch) -> None:
    conn = _Conn([_row(100001, "data-centers", 31, 65, 794, 790)])

    async def pool():
        return _Pool(conn)

    body = _get(monkeypatch, pool, {"state": "ga", "city": "Atlanta"}).json()
    assert body["scope"] == {"level": "city", "state_code": "GA", "state": "Georgia", "city": "Atlanta"}
    sql, params = conn.calls[1]  # calls[0] is the canonical-name lookup
    # Two legs (topic_meeting_year and recorded_meeting_year) each filter on state and city.
    assert params.count("GA") == 2 and params.count("atlanta") == 2
    assert "topic_meeting_year" in sql and "recorded_meeting_year" in sql


def test_city_scope_answers_the_canonical_name(monkeypatch) -> None:
    conn = _Conn([_row(100001, "data-centers", 31, 65, 794, 790)])
    conn.canonical = "Atlanta"

    async def pool():
        return _Pool(conn)

    body = _get(monkeypatch, pool, {"state": "ga", "city": "atlanta"}).json()
    assert body["scope"]["city"] == "Atlanta"
    assert conn.calls[0][1] == ("GA", "atlanta")
    assert conn.calls[1][1].count("atlanta") == 2  # the filter is unchanged


def test_source_filter_and_validation(monkeypatch) -> None:
    conn = _Conn([_row(83, "affordable-housing", 328, 552, source="civicsearch", has_story=False)])

    async def pool():
        return _Pool(conn)

    ok = _get(monkeypatch, pool, {"source": "CivicSearch"})
    assert ok.status_code == 200
    sql, params = conn.calls[0]
    assert "c.source = $" in sql
    assert params[-1] == "civicsearch"

    bad = _get(monkeypatch, pool, {"source": "unknown"})
    assert bad.status_code == 422


def test_too_few_recorded_meetings_makes_nothing_comparable() -> None:
    scope = build_scope("GA", "Smallville")
    out = ty.shape([_row(100005, "guns", 6, 7, 12, 15)], scope, 2025, 2026)
    assert out.topics[0].comparable is False


def test_share_over_one_is_never_drawn() -> None:
    out = ty.shape([_row(100005, "guns", 50, 30, 40, 40)], build_scope(None, None), 2025, 2026)
    assert out.topics[0].comparable is False


def test_thin_year() -> None:
    assert ty.thin_year(2025, 2026, 14038, 16873) is None
    assert ty.thin_year(2025, 2026, 1000, 200) == "2026"
    assert ty.thin_year(2025, 2026, 100, 900) == "2025"
    assert ty.thin_year(2025, 2026, 0, 0) is None


def test_full_year_through_december_is_not_partial() -> None:
    out = ty.shape([_row(100005, "guns", 60, 70, through=date(2026, 12, 31))], build_scope(None, None), 2025, 2026)
    assert out.year_b_partial is False


def test_db_failure_is_503(monkeypatch) -> None:
    async def pool():
        raise RuntimeError("down")

    assert _get(monkeypatch, pool).status_code == 503


# --- the live warehouse: the endpoint's numbers equal the marts' ----------------------------------------------------

_DB = {
    "host": os.environ.get("TOPIC_TEST_DB_HOST", "localhost"),
    "port": int(os.environ.get("TOPIC_TEST_DB_PORT", "5433")),
    "user": os.environ.get("POSTGRES_USER", "postgres"),
    "password": os.environ.get("POSTGRES_PASSWORD", ""),
    "database": "open_navigator",
}


@pytest.mark.parametrize("state", [None, "GA"])
def test_live_numbers_match_marts(monkeypatch, state: str | None) -> None:
    """#2926: each topic's year counts equal its own ``topic_meeting_year`` rows.

    Distinct videos in ``topic_transcript_link`` or ``data_center_meeting_mention`` are a different count.
    A curated topic and a CivicSearch theme can share a slug, so the check is per ``topic_id``.
    """
    yb = date.today().year
    ya = yb - 1

    async def run():
        try:
            pool = await asyncpg.create_pool(**_DB, min_size=1, max_size=2, timeout=3,
                                             server_settings={"search_path": "public"})
        except (TimeoutError, OSError, asyncpg.PostgresError):
            return None
        try:
            async with pool.acquire() as c:
                try:
                    rec = await c.fetchrow(
                        "SELECT coalesce(sum(recorded_meetings) FILTER (WHERE meeting_year = $1), 0)::int AS a,"
                        " coalesce(sum(recorded_meetings) FILTER (WHERE meeting_year = $2), 0)::int AS b"
                        " FROM recorded_meeting_year WHERE ($3::text IS NULL OR state_code = $3)", ya, yb, state)
                except asyncpg.exceptions.UndefinedTableError:
                    return None

                async def mart_for(topic_id: int):
                    return await c.fetchrow(
                        "SELECT coalesce(sum(meetings) FILTER (WHERE meeting_year = $1), 0)::int AS a,"
                        " coalesce(sum(meetings) FILTER (WHERE meeting_year = $2), 0)::int AS b"
                        " FROM topic_meeting_year m"
                        " WHERE m.topic_id = $4"
                        " AND ($3::text IS NULL OR m.state_code = $3)",
                        ya, yb, state, topic_id,
                    )

                async def get_pool():
                    return pool

                body = await _get_async(monkeypatch, get_pool, {"state": state} if state else None)
                assert body["recorded_a"] == rec["a"] and body["recorded_b"] == rec["b"]

                def rows(slug: str, source: str | None = None) -> list[dict]:
                    return [
                        t for t in body["topics"]
                        if t["slug"] == slug and (source is None or t["source"] == source)
                    ]

                guns_rows = rows("guns")
                dc_rows = rows("data-centers")
                housing_rows = rows("affordable-housing")
                # Theme 83 merged into the curated topic (#1851) and is not a row of its own.
                assert len(guns_rows) == 1 and len(dc_rows) == 1 and len(housing_rows) == 1
                guns = guns_rows[0]
                housing = housing_rows[0]
                assert guns["source"] == "curated" and guns["has_story"] is True
                assert dc_rows[0]["has_story"] is True
                assert housing["source"] == "curated" and int(housing["topic_id"]) != 83
                for topic in guns_rows + dc_rows + housing_rows:
                    mart = await mart_for(int(topic["topic_id"]))
                    assert (topic["meetings_a"], topic["meetings_b"]) == (mart["a"], mart["b"]), topic["slug"]
                if rec["b"]:
                    assert guns["share_b"] == pytest.approx(guns["meetings_b"] / rec["b"], abs=1e-6)
                return "ok"
        finally:
            await pool.close()

    if asyncio.run(run()) is None:
        pytest.skip("local warehouse not reachable")


async def _get_async(monkeypatch, pool_factory, params):
    monkeypatch.setattr(ty, "get_db_pool", pool_factory)
    app = FastAPI()
    app.include_router(ty.router)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        return (await c.get("/api/topics/yoy", params=params)).json()


class _HeatConn(_Conn):
    """Routes the #1407 heat query to its own rows (test stand-ins, not warehouse figures)."""

    def __init__(self, rows, heat_rows=None, heat_error=False):
        super().__init__(rows)
        self.heat_rows = heat_rows or []
        self.heat_error = heat_error

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if "meeting_speaker_topic_side" in sql:
            if self.heat_error:
                raise asyncpg.exceptions.UndefinedTableError('relation "meeting_speaker_topic_side" does not exist')
            return self.heat_rows
        return self.rows


def test_heat_mean_needs_the_minimum_rated_and_is_scoped(monkeypatch) -> None:
    conn = _HeatConn(
        [_row(100001, "data-centers", 31, 65), _row(100005, "guns", 40, 50)],
        heat_rows=[{"topic_id": 100001, "heat_rated": 25, "heat_mean": 3.55},
                   {"topic_id": 100005, "heat_rated": 19, "heat_mean": 4.9}],
    )

    async def pool():
        return _Pool(conn)

    body = _get(monkeypatch, pool, {"state": "GA", "city": "Atlanta"}).json()
    by = {t["slug"]: t for t in body["topics"]}
    assert body["min_heat_rated"] == ty.MIN_HEAT_RATED == 20
    assert by["data-centers"]["heat_rated"] == 25 and by["data-centers"]["heat_mean"] == 3.55
    assert by["guns"]["heat_rated"] == 19 and by["guns"]["heat_mean"] is None  # too few rated: no mean
    sql, params = next(c for c in conn.calls if "meeting_speaker_topic_side" in c[0])
    assert params == ("GA", "atlanta") and "h.heat IS NOT NULL" in sql


def test_missing_heat_table_leaves_heat_empty_not_a_failed_page(monkeypatch) -> None:
    conn = _HeatConn([_row(100001, "data-centers", 31, 65)], heat_error=True)

    async def pool():
        return _Pool(conn)

    r = _get(monkeypatch, pool)
    assert r.status_code == 200
    t = r.json()["topics"][0]
    assert t["heat_rated"] == 0 and t["heat_mean"] is None


def test_merged_and_retired_themes_never_appear(monkeypatch) -> None:
    # #1851: theme 30 (Parks and Recreation) merged into parks-funding; theme 48 (Color references) retired.
    conn = _Conn([
        _row(100016, "parks-funding", 40, 60),
        _row(30, "parks-and-recreation", 50, 70, source="civicsearch", has_story=False),
        _row(48, "color-references", 20, 30, source="civicsearch", has_story=False),
    ])

    async def pool():
        return _Pool(conn)

    r = _get(monkeypatch, pool)
    assert r.status_code == 200
    assert [t["slug"] for t in r.json()["topics"]] == ["parks-funding"]


# --- mentions per meeting (#2559): the share's minimums, "not comparable" otherwise ------------------------------------


def _with_mentions(row: dict, ta: int | None, ca: int, tb: int | None, cb: int) -> dict:
    return {**row, "mentions_total_a": ta, "counted_a": ca, "mentions_total_b": tb, "counted_b": cb}


def test_mentions_per_meeting_is_total_over_counted_meetings() -> None:
    row = _with_mentions(_row(100002, "guns", 40, 60, 1000, 1200), 100, 40, 270, 60)
    t = ty.shape([row], build_scope(None, None), 2025, 2026).topics[0]
    assert t.comparable is True
    assert t.mentions_per_meeting_a == 2.5 and t.mentions_per_meeting_b == 4.5


def test_mentions_per_meeting_is_null_where_the_share_is_not_comparable() -> None:
    # 12 recorded meetings: under the 20 minimum, so neither the share nor the average is shown.
    row = _with_mentions(_row(100005, "guns", 6, 7, 12, 15), 30, 6, 40, 7)
    t = ty.shape([row], build_scope(None, None), 2025, 2026).topics[0]
    assert t.comparable is False
    assert t.mentions_per_meeting_a is None and t.mentions_per_meeting_b is None


def test_mentions_per_meeting_needs_three_counted_meetings_and_never_reads_a_backlog_as_zero() -> None:
    row = _with_mentions(_row(100002, "guns", 40, 60, 1000, 1200), 5, 2, None, 0)
    t = ty.shape([row], build_scope(None, None), 2025, 2026).topics[0]
    assert t.comparable is True
    assert t.mentions_per_meeting_a is None  # 2 counted meetings: noise
    assert t.mentions_per_meeting_b is None  # none counted yet: not zero


def test_mentions_per_meeting_helper_minimums() -> None:
    from api.routes.topic_timeline import mentions_per_meeting as mpm

    assert mpm(90, 30, 30, 100) == 3.0
    assert mpm(90, 30, 30, 19) is None  # fewer than 20 recorded meetings
    assert mpm(6, 2, 2, 100) is None  # fewer than 3 topic meetings
    assert mpm(9, 3, 3, 100) == 3.0
    assert mpm(0, 5, 5, 100) == 0.0  # counted, none found: a real zero, not a missing value
    assert mpm(90, 30, 30, None) is None
    assert mpm(90, 31, 30, 100) is None  # counted above topic meetings: broken join
    assert mpm(None, 3, 3, 100) is None


def test_missing_mentions_columns_degrade_to_null_not_503(monkeypatch) -> None:
    """#2559: the API may deploy before topic_meeting_year is rebuilt: retry the old SQL, mentions null."""

    class _OldMartConn(_Conn):
        async def fetch(self, sql: str, *params: Any):
            self.calls.append((sql, params))
            if "mentions_total" in sql:
                raise asyncpg.exceptions.UndefinedColumnError('column "mentions_total" does not exist')
            return self.rows

    conn = _OldMartConn([_row(100002, "guns", 40, 60, 1000, 1200)])

    async def pool():
        return _Pool(conn)

    r = _get(monkeypatch, pool)
    assert r.status_code == 200
    t = r.json()["topics"][0]
    assert t["comparable"] is True and t["share_b"] == round(60 / 1200, 6)
    assert t["mentions_per_meeting_a"] is None and t["mentions_per_meeting_b"] is None
    assert "mentions_total" not in ty.yoy_sql(build_scope(None, None), 2025, 2026, None, with_mentions=False)[0]
