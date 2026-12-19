"""Unit tests for the LocalView caption-stamp backfill CLI (#4305). No warehouse."""

from __future__ import annotations

import pytest
from ingestion.youtube.strip_caption_stamps import (
    BackfillProjection,
    StampCounts,
    dbt_batch_command,
    format_projection,
    project_backfill,
    staging_still_keeps_stamps,
)


def test_project_backfill_leads_with_batches_and_days():
    proj = project_backfill(remaining=72_387, batch=2_000, seconds_per_batch=120.0)
    assert proj.batches == 37
    assert proj.total_seconds == pytest.approx(37 * 120.0)
    assert proj.days == pytest.approx((37 * 120.0) / 86_400.0)
    assert not proj.exceeds_safe_limit
    line = format_projection(proj)
    assert "72,387" in line
    assert "37" in line
    assert "days" in line


def test_project_backfill_flags_over_three_days():
    # 72,387 / 200 batches ≈ 362; 362 * 15 min = 90.5 hours ≈ 3.77 days
    proj = project_backfill(remaining=72_387, batch=200, seconds_per_batch=900.0)
    assert proj.exceeds_safe_limit
    assert "over the 3-day safe limit" in format_projection(proj)


def test_project_backfill_zero_remaining():
    proj = project_backfill(remaining=0, batch=200, seconds_per_batch=60.0)
    assert proj == BackfillProjection(
        remaining=0, batch=200, seconds_per_batch=60.0, batches=0, total_seconds=0.0
    )


def test_project_backfill_rejects_bad_args():
    with pytest.raises(ValueError):
        project_backfill(remaining=10, batch=0, seconds_per_batch=1.0)
    with pytest.raises(ValueError):
        project_backfill(remaining=10, batch=10, seconds_per_batch=-1.0)


def test_stamp_counts_remaining_is_bottleneck():
    assert StampCounts(events_text_search=100, event_documents=40, intros_on_stamped=5).remaining == 100
    assert StampCounts(events_text_search=10, event_documents=40, intros_on_stamped=0).remaining == 40


def test_dbt_batch_command_selects_both_marts():
    cmd = dbt_batch_command(batch=200)
    assert cmd[1:3] == ["-m", "hosting.dbt_guard"]
    assert "run" in cmd
    assert "events_text_search" in cmd
    assert "event_documents" in cmd
    assert "{strip_timestamps_batch: 200}" in cmd


class _FakeCursor:
    def __init__(self, row):
        self._row = row

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        assert "pg_get_viewdef" in sql

    def fetchone(self):
        return self._row


class _FakeConn:
    def __init__(self, row):
        self._row = row

    def cursor(self):
        return _FakeCursor(self._row)


def test_stale_staging_view_is_refused():
    # A view built before the fix passes bronze raw_text straight through.
    assert staging_still_keeps_stamps(_FakeConn(("SELECT raw_text FROM bronze.x",)))
    assert staging_still_keeps_stamps(_FakeConn(None))


def test_rebuilt_staging_view_is_allowed():
    rebuilt = "SELECT regexp_replace(raw_text, '\\[\\d+:\\d{2}(:\\d{2})?\\]\\s*', '', 'g') AS raw_text"
    assert not staging_still_keeps_stamps(_FakeConn((rebuilt,)))
