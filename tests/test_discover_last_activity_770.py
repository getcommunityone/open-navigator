"""#770, #4593: Discover Last activity reads channel_checked_at and site_checked_at as well as discovered_at."""

from __future__ import annotations

import inspect
from unittest.mock import MagicMock

from api.batch_jobs import batch_job_db as bj


def _conn(count: int, site_count: int = 0):
    conn = MagicMock()
    cur = MagicMock()
    rows = [("channel_checked_at", count)]
    if site_count:
        rows.append(("site_checked_at", site_count))
    cur.fetchall.return_value = rows
    conn.cursor.return_value.__enter__.return_value = cur
    conn.cursor.return_value = MagicMock(__enter__=MagicMock(return_value=cur), __exit__=MagicMock(return_value=False))
    return conn, cur


def test_both_tables_with_the_column_use_greatest():
    conn, cur = _conn(2)
    assert bj.discover_last_at_sql(conn) == "GREATEST(discovered_at, channel_checked_at)"
    sql = cur.execute.call_args.args[0]
    assert "information_schema.columns" in sql and "ALTER" not in sql.upper()


def test_site_checked_at_counts_too_4593():
    """A run whose searches are used up stamps only site_checked_at, so the clock must read it (#4593)."""
    conn, _ = _conn(2, site_count=2)
    assert bj.discover_last_at_sql(conn) == "GREATEST(discovered_at, channel_checked_at, site_checked_at)"


def test_site_checked_at_on_one_table_only_is_left_out_4593():
    conn, _ = _conn(2, site_count=1)
    assert bj.discover_last_at_sql(conn) == "GREATEST(discovered_at, channel_checked_at)"


def test_optional_tables_use_the_same_stamps_4593():
    assert bj._discover_activity_expr({"channel_checked_at", "site_checked_at", "youtube_channel_id"}) == (
        "GREATEST(discovered_at, channel_checked_at, site_checked_at)"
    )
    assert bj._discover_activity_expr(set()) == "discovered_at"
    src = inspect.getsource(bj.pipeline_stage_report)
    assert "_discover_activity_expr(cols_present)" in src
    assert "'site_checked_at'" in src


def test_without_the_column_it_reads_discovered_at_only():
    conn, _ = _conn(1)
    assert bj.discover_last_at_sql(conn) == "discovered_at"


def test_a_failed_lookup_falls_back_to_discovered_at():
    conn, cur = _conn(2)
    cur.execute.side_effect = RuntimeError("permission denied")
    assert bj.discover_last_at_sql(conn) == "discovered_at"
    conn.rollback.assert_called()


def test_pipeline_stage_report_uses_it_for_the_discover_stage():
    src = inspect.getsource(bj.pipeline_stage_report)
    assert "discover_last_at_sql(conn)" in src
    assert "MAX(s.activity_at)" in src and "MAX(activity_at)" in src
