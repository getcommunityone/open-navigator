"""#4332: past-month catalog counts must not go down for government channels."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from scrapers.youtube.check_channel_catalog_months import (
    MonthCount,
    current_month_label,
    find_drops,
    load_snapshot,
    save_snapshot,
)


def test_find_drops_flags_a_past_month_that_lost_videos(tmp_path: Path):
    previous = {
        "UC74dczS0B3MhDhUHp2ZGRPA": {
            "2026-06": 23,
            "2026-07": 22,
            "2026-08": 24,
            "2026-11": 18,
        }
    }
    # A vanished month is absent from the query result (GROUP BY only returns months that still have rows).
    current = [
        MonthCount("UC74dczS0B3MhDhUHp2ZGRPA", "2026-06", 23, "City of Tuscaloosa", "AL"),
        MonthCount("UC74dczS0B3MhDhUHp2ZGRPA", "2026-11", 18, "City of Tuscaloosa", "AL"),
    ]
    drops = find_drops(current, previous, today=date(2026, 12, 17))
    assert [(d.calendar_month, d.was, d.now) for d in drops] == [
        ("2026-07", 22, 0),
        ("2026-08", 24, 0),
    ]


def test_find_drops_ignores_the_current_month_still_filling():
    month = current_month_label(date(2026, 12, 17))
    previous = {"UC_x": {month: 10, "2026-11": 5}}
    current = [MonthCount("UC_x", month, 3), MonthCount("UC_x", "2026-11", 5)]
    assert find_drops(current, previous, today=date(2026, 12, 17)) == []


def test_snapshot_round_trip(tmp_path: Path):
    path = tmp_path / "youtube_catalog_month_counts.json"
    rows = [MonthCount("UC_a", "2026-07", 22, "A", "AL")]
    save_snapshot(path, rows, previous={})
    loaded = load_snapshot(path)
    assert loaded == {"UC_a": {"2026-07": 22}}
    save_snapshot(path, [MonthCount("UC_a", "2026-07", 20)], previous=loaded)
    # Re-read after a drop was recorded in the new snapshot (baseline moves forward).
    assert load_snapshot(path)["UC_a"]["2026-07"] == 20
