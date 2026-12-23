"""#5051: the Cities 100,000+ Filter, the recent-meetings rule and the job-watch resume call."""

from __future__ import annotations

import io
import json
from typing import Any, Self

import pytest

from api.batch_jobs import cohorts, held_places


class _Cursor:
    def __init__(self, present: set[str], rows: list[tuple[Any, ...]] | None = None) -> None:
        self.present = present
        self.rows = rows or []
        self.sql: list[str] = []
        self._last: list[tuple[Any, ...]] = []

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_a: object) -> None:
        return None

    def execute(self, sql: str, params: Any = None) -> None:
        self.sql.append(sql)
        if "to_regclass" in sql:
            self._last = [(t,) for t in params[0] if t in self.present]
        else:
            self._last = self.rows

    def fetchall(self) -> list[tuple[Any, ...]]:
        return self._last


class _Conn:
    def __init__(self, cur: _Cursor) -> None:
        self.cur = cur

    def cursor(self) -> _Cursor:
        return self.cur


def test_large_cities_is_the_default_cohort_and_a_place_cohort() -> None:
    assert cohorts.DEFAULT_COHORT == "large_cities"
    assert "large_cities" in cohorts.COHORT_NAMES
    assert "large_cities" in cohorts.JURISDICTION_COHORTS
    assert cohorts.LARGE_CITY_MIN_POPULATION == 100_000
    with pytest.raises(ValueError):
        cohorts.cohort_state_codes("large_cities")


def test_large_city_ids_use_the_population_floor() -> None:
    cur = _Cursor(set(), rows=[("tuscaloosa_0177256",), ("birmingham_0107000",)])
    ids = cohorts.large_city_jurisdiction_ids(_Conn(cur))
    assert ids == {"tuscaloosa_0177256", "birmingham_0107000"}
    assert "jurisdiction_type = 'city'" in cur.sql[-1]
    assert "%(min_pop)s" in cur.sql[-1]
    assert cohorts.cohort_jurisdiction_ids("priority", _Conn(cur)) is None


def test_recent_meetings_rule_counts_two_dates_in_forty_five_days() -> None:
    present = {"intermediate.int_recorded_meeting", "intermediate.int_internet_archive_meeting"}
    sql = held_places.recent_meetings_sql(present)
    assert sql is not None
    assert "int_internet_archive_meeting" in sql and "int_recorded_meeting" in sql
    assert "CURRENT_DATE - 45" in sql
    assert "COUNT(DISTINCT meeting_date) >= 2" in sql
    # A station's or school's upload isn't the place's meeting (#4740).
    assert "is_government_meeting OR in_meeting_video_jurisdiction" in sql
    assert held_places.recent_meetings_sql(set()) is None
    only_archive = held_places.recent_meetings_sql({"intermediate.int_internet_archive_meeting"})
    assert only_archive is not None and "int_recorded_meeting" not in only_archive


def test_held_places_include_recent_meetings() -> None:
    cur = _Cursor({"bronze.bronze_event_youtube", "intermediate.int_internet_archive_meeting"})
    sql = held_places.held_places_sql(_Conn(cur))
    assert "bronze.bronze_event_youtube" in sql
    assert "int_internet_archive_meeting" in sql
    assert "COUNT(DISTINCT meeting_date) >= 2" in sql


def test_discover_launch_passes_the_large_cities_cohort(monkeypatch: pytest.MonkeyPatch) -> None:
    from api.routes import batch_jobs

    argv = batch_jobs._discover_argv(["AL", "GA"], "large_cities")
    assert argv[argv.index("--cohort") + 1] == "large_cities"
    backfill, _env = batch_jobs._build_launch_argv("backfill", states=["AL"], cohort="large_cities", n=5, parallel=1)
    assert backfill[backfill.index("--cohort") + 1] == "large_cities"
    assert "--cohort" not in batch_jobs._discover_argv(["AL"], "priority")
    # #5149: biggest first either way; the size floor is for the Filters that hold small places.
    assert argv[argv.index("--order") + 1] == "largest-first" and "--min-population" not in argv
    every = batch_jobs._discover_argv(["AL"], "all")
    assert every[every.index("--min-population") + 1] == "10000"
    assert batch_jobs._parse_dashboard_cohort("large_cities") == "large_cities"


def test_stage_report_and_states_scope_to_large_cities(monkeypatch: pytest.MonkeyPatch) -> None:
    from api.batch_jobs import batch_job_db

    monkeypatch.setattr(cohorts, "large_city_jurisdiction_ids", lambda _conn, **_k: {"tuscaloosa_0177256"})
    jids, states = batch_job_db._stage_report_filters("large_cities", object())
    assert jids == ["tuscaloosa_0177256"] and states is None
    cur = _Cursor(set(), rows=[("AL",)])
    assert cohorts.cohort_state_codes("large_cities", conn=_Conn(cur)) == ["AL"]


def test_job_watch_asks_the_api_to_resume() -> None:
    from core_lib import job_watch

    called: list[str] = []

    def opener(url: str, timeout: float) -> io.BytesIO:
        called.append(url)
        return io.BytesIO(json.dumps({"resumed_steps": ["discover"], "auto_resume_note": ""}).encode())

    assert job_watch.poke_auto_resume("http://localhost:8001", opener=opener) is True
    assert called == ["http://localhost:8001/api/batch-jobs/launch"]
    assert job_watch.poke_auto_resume("0", opener=opener) is False

    def down(url: str, timeout: float) -> io.BytesIO:
        raise OSError("connection refused")

    assert job_watch.poke_auto_resume("http://localhost:8001", opener=down) is False

    def odd(url: str, timeout: float) -> io.BytesIO:
        return io.BytesIO(b"null")

    assert job_watch.poke_auto_resume("http://localhost:8001", opener=odd) is False


def test_large_cities_need_recent_meetings_not_just_a_channel() -> None:
    from api.batch_jobs import discover_misses

    assert held_places.recent_only_cohort("large_cities") is True
    assert not any(held_places.recent_only_cohort(c) for c in ("all", "priority", "data_centers", None))
    present = {"bronze.bronze_event_youtube", "bronze.bronze_manual_recording"}
    strict = held_places.held_places_sql(_Conn(_Cursor(present)), recent_only=True)
    assert "bronze_manual_recording" not in strict
    assert "published_at::date" in strict and "COUNT(DISTINCT meeting_date) >= 2" in strict
    cols = {
        "bronze_jurisdictions_counties_scraped": {"youtube_channel_id", "youtube_channel_url"},
        "bronze_jurisdictions_municipalities_scraped": {"youtube_channel_id", "youtube_channel_url"},
    }
    assert "AND NOT (h.jurisdiction_id IS NOT NULL)" in discover_misses.build_jurisdictions_sql(
        cols, "SELECT 1", recent_only=True
    )
    assert "AND NOT (COALESCE(s.has_ch, false)" in discover_misses.build_jurisdictions_sql(cols, "SELECT 1")


def test_dates_are_counted_within_one_source() -> None:
    sql = held_places.recent_meetings_sql(
        {"intermediate.int_recorded_meeting", "bronze.bronze_event_youtube"}
    )
    assert sql is not None
    assert sql.count("HAVING COUNT(DISTINCT meeting_date) >= 2") == 2
    assert "UNION ALL" not in sql


def test_platform_video_and_unified_government_5110() -> None:
    sql = held_places.held_places_sql(_Conn(_Cursor({"bronze.bronze_platform_meeting"})), recent_only=True)
    assert "NULLIF(video_url, '') IS NOT NULL AND title ~*" in sql
    assert "WHEN 'clarke_13059' THEN ARRAY['clarke_13059', 'athens_clarke_county_unified_government_balance__1303440']" in sql
