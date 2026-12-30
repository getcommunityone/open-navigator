"""GET /api/topics/{topic}/timeline and /period-compare (#1140)."""
from __future__ import annotations

import asyncio
import re
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import pytest
import yaml
from fastapi import FastAPI

from core_lib.text import place_name_sql

from api.routes import topic_timeline as tt
from api.routes.data_centers import MENTION_LEAN_SQL


class _Conn:
    """Answers by matching a fragment of the SQL; records every call."""

    def __init__(self, fetch: dict[str, list[dict[str, Any]]], topic: dict | None, existing: set[str]):
        self.fetch_map = fetch
        self.topic = topic
        self.existing = existing
        self.canonical: str | None = None
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        # The main FROM decides (a LATERAL subquery may name another table later in the SQL).
        hits = [(sql.index(frag), rows) for frag, rows in self.fetch_map.items() if frag in sql]
        if hits:
            return min(hits, key=lambda h: h[0])[1]
        return []

    async def fetchrow(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return self.topic

    async def fetchval(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if sql == tt.CANONICAL_CITY_SQL:
            return self.canonical
        return params[0] in self.existing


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


def _get(monkeypatch, conn: _Conn, path: str, params: dict | None = None) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(tt, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(tt.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(path, params=params)

    return asyncio.run(go())


ALL = {"recorded_meeting_year", "data_center_meeting_lean", "topic_meeting_lean", "topic_legislation_bill"}
DC_TOPIC = {"topic_id": 100001, "name": "Data centers"}


def test_timeline_years_are_strings_gaps_are_absent_and_share_is_real(monkeypatch) -> None:
    conn = _Conn(
        {
            "sum(m.meetings)::int AS meetings": [
                {"y": 2023, "meetings": 4, "passages": 4},
                {"y": 2025, "meetings": 4, "passages": 5},
                {"y": 2026, "meetings": 38, "passages": 237},
                {"y": None, "meetings": 1, "passages": 1},
            ],
            "FROM recorded_meeting_year r": [
                {"y": 2023, "recorded": 243},
                {"y": 2024, "recorded": 7},
                {"y": 2025, "recorded": 271},
                {"y": 2026, "recorded": 509},
            ],
            "FROM data_center_meeting_lean l": [
                {"meeting_date": date(2026, 3, 2), "outcome": "approved", "jurisdiction_name": "Abilene", "state_code": "TX",
                 "video_id": "v1", "title": "City Council", "video_url": "https://www.youtube.com/watch?v=v1"},
                {"meeting_date": date(2026, 4, 2), "outcome": "discussed_no_action", "jurisdiction_name": "Waco",
                 "state_code": "TX", "video_id": "v2", "title": None, "video_url": None},
            ],
        },
        DC_TOPIC,
        {"recorded_meeting_year", "data_center_meeting_lean"},
    )
    r = _get(monkeypatch, conn, "/api/topics/data-centers/timeline", {"state": "tx"})
    assert r.status_code == 200
    body = r.json()
    assert body["scope"] == {"level": "state", "state_code": "TX", "state": "Texas", "city": None}
    years = {y["year"]: y for y in body["years"]}
    assert list(years) == ["2023", "2024", "2025", "2026"]
    assert all(isinstance(y["year"], str) for y in body["years"])
    # 2024: recorded meetings but no data center meetings → a real 0 with its denominator, not invented passages.
    assert years["2024"] == {"year": "2024", "meetings": 0, "passages": 0, "all_recorded_meetings": 7, "share": 0.0,
                              "mentions_per_meeting": None, "mentions_counted_meetings": None}
    assert years["2026"]["share"] == round(38 / 509, 6)
    assert body["undated_meetings"] == 1
    assert body["total_meetings"] == 47 and body["total_passages"] == 247
    # Only real outcomes become milestones; the AI source is labelled; no bills relation → not available.
    assert [m["kind"] for m in body["milestones"]] == ["approved"]
    assert body["milestones"][0]["source"] == "ai_reading"
    assert body["milestones"][0]["date"] == "2026-03-02"
    assert body["bills_available"] is False and body["coverage_available"] is True
    years_sql = next(s for s, _ in conn.calls if "sum(m.meetings)::int AS meetings" in s)
    assert "m.state_code = $2" in years_sql


def test_year_with_nothing_recorded_is_left_out(monkeypatch) -> None:
    conn = _Conn(
        {
            "sum(m.meetings)::int AS meetings": [{"y": 2021, "meetings": 3, "passages": 3}, {"y": 2023, "meetings": 1, "passages": 1}],
            "FROM recorded_meeting_year r": [{"y": 2021, "recorded": 485}, {"y": 2023, "recorded": 243}],
        },
        DC_TOPIC,
        {"recorded_meeting_year"},
    )
    body = _get(monkeypatch, conn, "/api/topics/data-centers/timeline").json()
    assert [y["year"] for y in body["years"]] == ["2021", "2023"]
    assert body["scope"]["level"] == "national"
    assert body["milestones"] == []


def test_other_topic_reads_topic_links_and_bills_when_present(monkeypatch) -> None:
    conn = _Conn(
        {
            "sum(m.meetings)::int AS meetings": [{"y": 2025, "meetings": 10, "passages": None}],
            "FROM recorded_meeting_year r": [{"y": 2025, "recorded": 100}],
            "FROM topic_meeting_lean l": [
                {"meeting_date": date(2025, 5, 1), "outcome": "blocked", "jurisdiction_name": "Calgary", "state_code": "UT",
                 "video_id": "f1", "title": "Council", "video_url": None},
            ],
            "FROM topic_legislation_bill b": [
                {"latest_action_date": date(2025, 3, 1), "state_code": "UT", "state": "Utah", "identifier": "HB 81",
                 "title": "Fluoride Amendments", "url": "https://openstates.org/x"},
            ],
        },
        {"topic_id": 100002, "name": "Water fluoridation"},
        ALL,
    )
    body = _get(monkeypatch, conn, "/api/topics/water-fluoridation/timeline", {"state": "UT"}).json()
    assert body["years"] == [{"year": "2025", "meetings": 10, "passages": None, "all_recorded_meetings": 100, "share": 0.1,
                              "mentions_per_meeting": None, "mentions_counted_meetings": None}]
    assert [(m["kind"], m["source"]) for m in body["milestones"]] == [("bill_enacted", "record"), ("blocked", "ai_reading")]
    assert body["milestones"][0]["title"] == "HB 81 · Fluoride Amendments"
    assert body["milestones"][1]["url"] == "https://www.youtube.com/watch?v=f1"
    assert body["bills_available"] is True
    bill_sql, bill_params = next((s, p) for s, p in conn.calls if "topic_legislation_bill b" in s)
    assert "status = 'enacted'" in bill_sql and bill_params == (100002, "UT")
    # The mart's column is last_action_date (#1274); reading latest_action_date made every timeline 503.
    assert "b.last_action_date AS latest_action_date" in bill_sql and "b.latest_action_date" not in bill_sql


def test_unknown_topic_is_404_and_bad_slug_never_reaches_sql(monkeypatch) -> None:
    conn = _Conn({}, None, ALL)
    assert _get(monkeypatch, conn, "/api/topics/no-such-topic/timeline").status_code == 404
    conn2 = _Conn({}, None, ALL)
    assert _get(monkeypatch, conn2, "/api/topics/DROP%20TABLE/timeline").status_code == 404
    assert conn2.calls == []


def test_db_failure_is_503(monkeypatch) -> None:
    class Boom(_Conn):
        async def fetch(self, sql, *p):
            raise RuntimeError("down")

    assert _get(monkeypatch, Boom({}, DC_TOPIC, ALL), "/api/topics/data-centers/timeline").status_code == 503


def test_period_compare_hides_thin_rows_and_documents_thresholds(monkeypatch) -> None:
    conn = _Conn(
        {
            "WITH t AS": [
                {"k": "TX", "t0": 4, "t1": 38, "r0": 271, "r1": 509},
                {"k": "VA", "t0": 10, "t1": 20, "r0": 100, "r1": 120},
                {"k": "WY", "t0": 1, "t1": 1, "r0": 5, "r1": 30},  # too few recorded in 2025 → hidden
                {"k": "OH", "t0": 0, "t1": 0, "r0": 200, "r1": 200},  # never came up → not a row, not counted as hidden
                {"k": "ME", "t0": 1, "t1": 1, "r0": 50, "r1": 50},  # 2 topic meetings < 3 → hidden
            ]
        },
        DC_TOPIC,
        {"recorded_meeting_year"},
    )
    r = _get(monkeypatch, conn, "/api/topics/data-centers/period-compare", {"from": 2025, "to": 2026})
    assert r.status_code == 200
    body = r.json()
    assert body["from_year"] == "2025" and body["to_year"] == "2026" and body["grain"] == "state"
    assert body["min_recorded_meetings"] == tt.MIN_RECORDED_MEETINGS
    assert body["min_topic_meetings"] == tt.MIN_TOPIC_MEETINGS
    assert body["hidden_rows"] == 2
    assert [row["label"] for row in body["rows"]] == ["Virginia", "Texas"]
    tx = body["rows"][1]
    assert tx["earlier_share"] == round(4 / 271, 6) and tx["later_share"] == round(38 / 509, 6)
    _sql, params = next((s, p) for s, p in conn.calls if "WITH t AS" in s)
    assert params[:2] == (2025, 2026)


def test_period_compare_state_scope_groups_by_town(monkeypatch) -> None:
    conn = _Conn({"WITH t AS": [{"k": "Abilene", "t0": 2, "t1": 6, "r0": 40, "r1": 60}]}, DC_TOPIC, {"recorded_meeting_year"})
    body = _get(monkeypatch, conn, "/api/topics/data-centers/period-compare", {"state": "TX", "from": 2025, "to": 2026}).json()
    assert body["grain"] == "place"
    assert body["rows"][0]["label"] == "Abilene"
    sql = next(s for s, _ in conn.calls if "WITH t AS" in s)
    assert "m.jurisdiction_name AS k" in sql and "r.jurisdiction_name AS k" in sql


def test_period_compare_says_when_the_yearly_counts_are_not_loaded(monkeypatch) -> None:
    """#1202: with no recorded_meeting_year the rows are empty for a different reason than "no meetings"."""
    conn = _Conn({}, DC_TOPIC, set())
    body = _get(monkeypatch, conn, "/api/topics/data-centers/period-compare", {"from": 2025, "to": 2026}).json()
    assert body["rows"] == [] and body["hidden_rows"] == 0
    assert body["coverage_available"] is False
    assert not any("WITH t AS" in s for s, _ in conn.calls)  # nothing queried against a missing relation


def test_period_compare_with_counts_but_no_meetings_on_the_topic(monkeypatch) -> None:
    conn = _Conn({"WITH t AS": []}, DC_TOPIC, {"recorded_meeting_year"})
    body = _get(monkeypatch, conn, "/api/topics/data-centers/period-compare", {"from": 2025, "to": 2026}).json()
    assert body["rows"] == [] and body["hidden_rows"] == 0
    assert body["coverage_available"] is True


def test_period_compare_rejects_reversed_years(monkeypatch) -> None:
    conn = _Conn({}, DC_TOPIC, ALL)
    assert _get(monkeypatch, conn, "/api/topics/data-centers/period-compare", {"from": 2026, "to": 2025}).status_code == 422


def test_lean_table_of_another_shape_drops_milestones_not_the_line(monkeypatch) -> None:
    import asyncpg

    class _BadLean(_Conn):
        async def fetch(self, sql: str, *params: Any):
            if "FROM topic_meeting_lean l" in sql:
                self.calls.append((sql, params))
                raise asyncpg.exceptions.UndefinedColumnError('column l.outcome does not exist')
            return await super().fetch(sql, *params)

    conn = _BadLean(
        {"sum(m.meetings)::int AS meetings": [{"y": 2025, "meetings": 4, "passages": None}]},
        {"topic_id": 100002, "name": "Water fluoridation"},
        {"topic_meeting_lean"},
    )
    r = _get(monkeypatch, conn, "/api/topics/water-fluoridation/timeline")
    assert r.status_code == 200
    body = r.json()
    assert body["years"][0]["meetings"] == 4
    assert body["milestones"] == []
    lean_sql, lean_params = next((s, p) for s, p in conn.calls if "FROM topic_meeting_lean l" in s)
    assert "l.topic_id = $1" in lean_sql and lean_params[0] == 100002


def test_other_topics_read_outcome_group_so_votes_reach_the_track(monkeypatch) -> None:
    """#1278: topic_meeting_lean.outcome holds the topic's own labels (advanced / blocked, and for water fluoridation
    voted_to_keep_or_start / voted_to_end_fluoridation), so filtering it on the data-center words left only the
    tabled lane. The track reads outcome_group, which rolls every topic's labels up to the shared ones."""
    sql, params = tt.milestones_sql("water-fluoridation", tt.build_scope(None, None), 100002)
    assert params == [100002]
    assert "l.outcome_group IN ('advanced', 'blocked', 'tabled_or_deferred')" in sql
    assert "l.outcome_group AS action" in sql and "a.action AS outcome" in sql
    assert "l.outcome IN" not in sql and "'approved'" not in sql
    # The data-center branch keeps its own column and words.
    dc_sql, _ = tt.milestones_sql("data-centers", tt.build_scope(None, None))
    assert "l.dc_outcome IN ('approved', 'denied', 'moratorium', 'tabled_or_deferred')" in dc_sql

    # A fluoridation meeting that voted to keep or start it (outcome_group advanced), one that voted to end it
    # (blocked) and one tabled; the two that decided nothing are not milestones.
    conn = _Conn(
        {
            "sum(m.meetings)::int AS meetings": [{"y": 2025, "meetings": 5, "passages": None}],
            "FROM topic_meeting_lean l": [
                {"meeting_date": date(2025, 2, 3), "outcome": "advanced", "jurisdiction_name": "Ogden", "state_code": "UT",
                 "video_id": "k1", "title": "Council", "video_url": None},
                {"meeting_date": date(2025, 4, 7), "outcome": "blocked", "jurisdiction_name": "Lehi", "state_code": "UT",
                 "video_id": "e1", "title": "Council", "video_url": None},
                {"meeting_date": date(2025, 6, 2), "outcome": "tabled_or_deferred", "jurisdiction_name": "Provo",
                 "state_code": "UT", "video_id": "t1", "title": "Council", "video_url": None},
                {"meeting_date": date(2025, 7, 1), "outcome": "discussed_no_action", "jurisdiction_name": "Orem",
                 "state_code": "UT", "video_id": "d1", "title": "Council", "video_url": None},
                {"meeting_date": date(2025, 8, 1), "outcome": "no_item", "jurisdiction_name": "Sandy", "state_code": "UT",
                 "video_id": "n1", "title": "Council", "video_url": None},
            ],
        },
        {"topic_id": 100002, "name": "Water fluoridation"},
        {"topic_meeting_lean"},
    )
    body = _get(monkeypatch, conn, "/api/topics/water-fluoridation/timeline").json()
    assert [(m["kind"], m["place"], m["source"]) for m in body["milestones"]] == [
        ("advanced", "Ogden", "ai_reading"),
        ("blocked", "Lehi", "ai_reading"),
        ("tabled", "Provo", "ai_reading"),
    ]
    lean_sql = next(s for s, _ in conn.calls if "FROM topic_meeting_lean l" in s)
    assert "l.outcome_group IN" in lean_sql


@pytest.mark.parametrize(
    ("group", "kind"),
    [("advanced", "advanced"), ("blocked", "blocked"), ("tabled_or_deferred", "tabled"),
     ("discussed_no_action", None), ("no_item", None)],
)
def test_every_outcome_group_in_the_model_maps_to_a_lane_or_to_none(group: str, kind: str | None) -> None:
    """Each value topic_meeting_lean.outcome_group may hold (its accepted_values test) is either a lane or not a
    milestone."""
    schema = Path(__file__).resolve().parents[1] / "dbt_project/models/marts/_schema_topic_meeting_lean.yml"
    column = next(
        c for m in yaml.safe_load(schema.read_text())["models"] for c in m["columns"] if c["name"] == "outcome_group"
    )
    accepted = next(t["accepted_values"]["values"] for t in column["tests"] if "accepted_values" in t)
    assert group in accepted and len(accepted) == 5
    row = {"meeting_date": date(2025, 1, 6), "outcome": group, "jurisdiction_name": "Mesa", "state_code": "AZ",
           "video_id": "m1", "title": None, "video_url": None}
    assert [m.kind for m in tt.shape_milestones("pickleball", [row], [])] == ([kind] if kind else [])


def _model_columns(schema_file: str) -> set[str]:
    root = Path(__file__).resolve().parents[1] / "dbt_project" / "models" / "marts" / schema_file
    doc = yaml.safe_load(root.read_text())
    return {c["name"] for m in doc["models"] for c in m.get("columns", [])}


def test_lean_queries_read_only_columns_in_the_model_contract() -> None:
    """#1207: a column that exists only in one warehouse (excluded_no_item) made production's milestone query fail and
    the track silently empty. Every ``l.<col>`` the milestone SQL reads must be in the model's schema.yml."""
    dc_cols = _model_columns("_schema_data_center_meeting_lean.yml")
    topic_cols = _model_columns("_schema_topic_meeting_lean.yml")
    for slug, cols, tid in (("data-centers", dc_cols, None), ("guns", topic_cols, 7)):
        for scope in (tt.build_scope(None, None), tt.build_scope("GA", "Atlanta")):
            sql, _ = tt.milestones_sql(slug, scope, tid)
            used = set(re.findall(r"\bl\.([a-z_]+)", sql))
            assert used and used <= cols, f"{slug}: {sorted(used - cols)} not in the model"
    assert "excluded_no_item" not in MENTION_LEAN_SQL
    for col in ("dc_outcome", "public_lean", "video_id"):
        assert col in dc_cols


def test_city_scope_matches_the_government_exactly_not_as_a_substring():
    """#1171: ?city=Tuscaloosa must not also count Tuscaloosa County."""
    params: list[Any] = []
    clauses = tt._where(tt.build_scope("AL", "Tuscaloosa"), "state_code", ("city", "jurisdiction_name"), params)
    assert params == ["AL", "tuscaloosa"]  # the normalized name, compared whole: no %...% wildcards
    assert "ILIKE" not in clauses[1]
    assert clauses[1] == "(" + place_name_sql("city", "$2") + " OR " + place_name_sql("jurisdiction_name", "$2") + ")"


def test_timeline_scope_city_is_canonical_or_echoed(monkeypatch):
    """#1354: the lookup's name is answered; with no government the passed name is echoed and the rows are empty."""
    for canonical, passed, expected in (("Tuscaloosa", "tuscaloosa", "Tuscaloosa"), (None, "tusc", "tusc")):
        conn = _Conn({}, DC_TOPIC, {"recorded_meeting_year"})
        conn.canonical = canonical
        r = _get(monkeypatch, conn, "/api/topics/data-centers/timeline", {"state": "al", "city": passed})
        assert r.status_code == 200
        body = r.json()
        assert body["scope"] == {"level": "city", "state_code": "AL", "state": "Alabama", "city": expected}
        assert body["years"] == [] and body["total_meetings"] == 0
        lookup = [c for c in conn.calls if c[0] == tt.CANONICAL_CITY_SQL]
        assert len(lookup) == 1 and lookup[0][1] == ("AL", passed)


def test_state_scope_makes_no_canonical_lookup(monkeypatch):
    conn = _Conn({}, DC_TOPIC, {"recorded_meeting_year"})
    _get(monkeypatch, conn, "/api/topics/data-centers/timeline", {"state": "al"})
    assert not [c for c in conn.calls if c[0] == tt.CANONICAL_CITY_SQL]


def test_milestones_and_dc_timeline_exclude_student_events() -> None:
    """#2030: timeline milestones and data-center year/period counts exclude student-event videos."""
    from api.student_events import not_student_event

    gen_sql, _ = tt.milestones_sql("water-fluoridation", tt.build_scope(None, None), 100002)
    dc_sql, _ = tt.milestones_sql("data-centers", tt.build_scope(None, None))
    for sql in (gen_sql, dc_sql):
        assert not_student_event("a") in sql
    dc_years_sql, _ = tt.topic_years_sql("data-centers", None, tt.build_scope(None, None))
    assert not_student_event("d", "meeting_title") in dc_years_sql
    dc_period_sql, _, _ = tt.period_sql("data-centers", None, tt.build_scope(None, None), 2025, 2026)
    assert "FROM topic_meeting_year m" in dc_period_sql


@pytest.mark.parametrize("slug", ["data-centers", "traffic-safety"])
def test_trend_counts_come_from_the_same_table_as_every_other_count(slug: str) -> None:
    """#5299: the yearly trend and the period comparison add up to topic_meeting_year, like the maps and headlines."""
    scope = tt.build_scope("TX", None)
    years_sql, _ = tt.topic_years_sql(slug, 7, scope)
    period, _, _ = tt.period_sql(slug, 7, scope, 2025, 2026)
    for sql in (years_sql, period):
        assert "sum(m.meetings)::int" in sql and "FROM topic_meeting_year m" in sql
        assert "topic_transcript_link" not in sql


# --- mentions per meeting (#2559) ----------------------------------------------------------------------------------


def test_timeline_years_carry_mentions_per_meeting_only_where_comparable() -> None:
    from api.routes import topic_timeline as tt

    topic_rows = [{"y": 2024, "meetings": 30, "passages": None}, {"y": 2025, "meetings": 2, "passages": None},
                  {"y": 2026, "meetings": 30, "passages": None}]
    recorded = {2024: 400, 2025: 400, 2026: 10}
    mentions = {
        2024: {"mentions_total": 90, "counted": 30},
        2025: {"mentions_total": 8, "counted": 2},   # 2 topic meetings: not comparable
        2026: {"mentions_total": 90, "counted": 30}, # 10 recorded meetings: not comparable
    }
    years, *_ = tt.shape_years(topic_rows, recorded, mentions)
    by = {y.year: y for y in years}
    assert by["2024"].mentions_per_meeting == 3.0 and by["2024"].mentions_counted_meetings == 30
    assert by["2025"].mentions_per_meeting is None
    assert by["2026"].mentions_per_meeting is None
    assert all(isinstance(y.year, str) for y in years)


def test_timeline_without_mentions_data_has_no_average() -> None:
    from api.routes import topic_timeline as tt

    years, *_ = tt.shape_years([{"y": 2024, "meetings": 30, "passages": None}], {2024: 400})
    assert years[0].mentions_per_meeting is None and years[0].mentions_counted_meetings is None


def test_mentions_years_sql_reads_the_public_mart_per_scope() -> None:
    from api.routes import topic_timeline as tt

    sql, params = tt.mentions_years_sql(7, tt.build_scope("GA", None))
    assert "topic_meeting_year" in sql and "mentions_total" in sql and params[0] == 7 and "GA" in params
