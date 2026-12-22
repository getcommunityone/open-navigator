"""#1592: the jurisdictions behind the Discover failed badge.

Pure checks always run. The optional warehouse checks run only when TEST_PG_DSN names a disposable
database ending in ``test`` (``is_disposable_dsn``) that has the scraped-jurisdiction tables; CI runs
the equivalent fixture checks in ``tests/db/test_discover_misses_db_1659.py``.
"""

from __future__ import annotations

import os

import pytest

from api.batch_jobs import discover_misses as dm
from tests.test_failure_grid_800 import is_disposable_dsn


class _NoDb:
    def cursor(self):  # pragma: no cover - must never be reached
        raise AssertionError("validation must fail before any SQL")


@pytest.mark.parametrize(
    "kw",
    [{"entity": "parishes"}, {"status": "lost"}, {"sort": "payload; DROP TABLE x"}],
)
def test_bad_entity_status_or_sort_is_rejected_before_sql(kw):
    with pytest.raises(ValueError):
        dm.discover_misses(_NoDb(), **kw)


def test_sort_allow_list_and_statuses_match_the_contract():
    assert set(dm.SORT_COLUMNS) == {
        "state_code", "name", "entity", "status", "last_checked_at", "candidate_count", "checks_count",
    }
    assert set(dm.STATUSES) == set(dm.STATUS_LABELS)


def test_missing_means_no_channel_id_or_url_on_both_scraped_tables():
    sql = dm.build_sql(with_cohort=False)
    assert sql.count("COALESCE(NULLIF(s.youtube_channel_id, ''), NULLIF(s.youtube_channel_url, '')) IS NULL") == 2
    assert "bronze_jurisdictions_counties_scraped" in sql
    assert "bronze_jurisdictions_municipalities_scraped" in sql
    # The all-cohort path must not duplicate a scraped row when two jurisdictions share a geoid.
    assert "LIMIT 1" in sql
    assert "ANY(%(jids)s)" in dm.build_sql(with_cohort=True)


def test_missing_checked_column_reads_as_unknown_not_an_error():
    # A rebuilt scraped table has no channel_checked_at until Discover runs; the page must still load.
    sql = dm.build_sql(with_cohort=False, checked=frozenset({"counties"}))  # legacy two-table path
    assert sql.count("s.channel_checked_at AS channel_checked_at") == 1
    assert sql.count("NULL::timestamptz AS channel_checked_at") == 1
    assert "s.channel_checked_at AS channel_checked_at" not in dm.build_sql(with_cohort=False, checked=frozenset())


def test_empty_cohort_returns_zero_without_querying(monkeypatch):
    import api.batch_jobs.batch_job_db as db

    monkeypatch.setattr(db, "_stage_report_filters", lambda cohort, conn: ([], None))
    monkeypatch.setattr(dm, "_entities_with_checked_column", lambda conn: frozenset())
    out = dm.discover_misses(_NoDb(), cohort="data_centers", state="AL")
    assert out["total"] == 0 and out["rows"] == []
    assert set(out["status_counts"]) == set(dm.STATUSES)


DSN = os.environ.get("TEST_PG_DSN")


@pytest.fixture
def conn():
    if not is_disposable_dsn(DSN):
        pytest.skip("needs TEST_PG_DSN naming a disposable database whose name ends in 'test' (#1659)")
    psycopg2 = pytest.importorskip("psycopg2")
    c = psycopg2.connect(DSN)
    with c.cursor() as cur:
        cur.execute("SELECT to_regclass('bronze.bronze_jurisdictions_counties_scraped')")
        if cur.fetchone()[0] is None:
            c.close()
            pytest.skip("scraped-jurisdiction tables absent")
    yield c
    c.close()


@pytest.mark.parametrize("cohort", ["data_centers", "priority"])
def test_total_equals_the_discover_badge(conn, cohort):
    from api.batch_jobs.batch_job_db import pipeline_stage_report

    report = pipeline_stage_report(conn, cohort=cohort)
    badge = next(r for r in report["rows"] if r["stage"] == "discover" and r["scope"] == "ALL")
    out = dm.discover_misses(conn, cohort=cohort, limit=5)
    assert out["total"] == badge["failed"]
    assert sum(out["status_counts"].values()) == out["total"]
    assert sum(out["entity_counts"].values()) == out["total"]
    for st in report["states"][:3]:
        row = next(r for r in report["rows"] if r["stage"] == "discover" and r["scope"] == st)
        assert dm.discover_misses(conn, cohort=cohort, state=st, limit=1)["total"] == row["failed"]


def test_filters_narrow_and_rows_carry_detail(conn):
    out = dm.discover_misses(conn, cohort="priority", entity="counties", limit=5)
    assert all(r["entity"] == "counties" for r in out["rows"])
    assert out["total"] == out["entity_counts"]["counties"]
    for r in out["rows"]:
        assert r["status"] in dm.STATUSES
        assert r["state_code"] and r["geoid"]


def test_search_text_matches_wildcards_literally():
    assert dm._like_escape("50%_off\\x") == "50\\%\\_off\\\\x"


def test_discover_misses_uses_pipeline_report_states_not_full_stage_report(monkeypatch):
    """#1658: ALL-state drill-down reads states from pipeline_report_states, never pipeline_stage_report."""
    import api.batch_jobs.batch_job_db as db

    def _boom(*_args, **_kwargs):
        raise AssertionError("discover_misses must not call pipeline_stage_report")

    seen: list[dict[str, object]] = []

    def _fake_states(conn, cohort=None, *, _filters=None):
        seen.append({"cohort": cohort, "_filters": _filters})
        return []

    monkeypatch.setattr(db, "pipeline_stage_report", _boom)
    monkeypatch.setattr(db, "pipeline_report_states", _fake_states)
    monkeypatch.setattr(db, "_stage_report_filters", lambda cohort, conn: (None, ["AL", "GA"]))

    out = dm.discover_misses(_NoDb(), cohort="priority", state=None)
    assert out["total"] == 0 and out["rows"] == []
    assert seen == [{"cohort": "priority", "_filters": (None, ["AL", "GA"])}]


def test_five_government_types_and_municipalities_alias_3947():
    """#3947, #4557: special districts are the fifth type, listed last."""
    assert dm.ENTITIES == ("counties", "cities", "townships", "school_districts", "special_districts")
    assert dm.ENTITY_ALIASES["municipalities"] == "cities"


def test_jurisdictions_sql_uses_the_report_denominator_3947():
    full = {"youtube_channel_id", "youtube_channel_url", "homepage_url", "discovered_at", "channel_checked_at", "payload"}
    sql = dm.build_jurisdictions_sql(
        {
            "bronze_jurisdictions_counties_scraped": full,
            "bronze_jurisdictions_municipalities_scraped": full,
            "bronze_jurisdictions_townships_scraped": full,
            # No channel columns: the report leaves this table out, so the drilldown must too.
            "bronze_jurisdictions_school_districts_scraped": {"usps", "geoid"},
        },
        "SELECT 'held_here'::text AS jurisdiction_id",
    )
    assert "held_here" in sql and "OR h.jurisdiction_id IS NOT NULL" in sql
    assert "FROM govs j" in sql and "SELECT * FROM public.jurisdictions" in sql
    assert "intermediate.int_events_channels" in sql
    assert "bronze.bronze_jurisdictions_townships_scraped" in sql
    assert "bronze_jurisdictions_school_districts_scraped" not in sql
    assert "COALESCE(j.is_government, false)" in sql
    for t in ("'county'", "'city'", "'town'", "'school_district'", "'special_district'"):
        assert t in sql


def test_jurisdictions_sql_reads_the_governments_list_4557():
    """#4557: given governments_sql, the drilldown reads it in place of public.jurisdictions."""
    sql = dm.build_jurisdictions_sql(
        {"bronze_jurisdictions_special_districts_scraped": {"youtube_channel_id", "youtube_channel_url"}},
        "SELECT NULL::text AS jurisdiction_id WHERE false",
        "SELECT 'govs_here'::text AS jurisdiction_id",
    )
    assert "govs_here" in sql and "SELECT * FROM public.jurisdictions" not in sql
    assert "bronze.bronze_jurisdictions_special_districts_scraped" in sql


def test_jurisdictions_sql_reads_missing_columns_as_unknown_3947():
    sql = dm.build_jurisdictions_sql(
        {"bronze_jurisdictions_counties_scraped": {"youtube_channel_id", "youtube_channel_url"}},
        "SELECT NULL::text AS jurisdiction_id WHERE false",
    )
    assert "NULL::timestamptz AS channel_checked_at" in sql
    assert "NULL::jsonb AS payload" in sql
