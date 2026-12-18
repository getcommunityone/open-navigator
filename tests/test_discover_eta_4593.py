"""#4593: Discover's pace and ETA on the batch-jobs page, and the log pace for a running Discover."""

from __future__ import annotations

import inspect
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from api.batch_jobs import batch_job_db as bj
from api.batch_jobs.discover_eta import apply_discover_eta, discover_eta, discover_log_pace


def test_normal_pace_uses_the_last_24_hours():
    out = discover_eta(places_left=4800, searched_24h=240, searched_today=100, quota_out=False)
    assert out["rate_per_hour"] == 10.0
    assert out["eta_hours"] == 480.0
    assert out["eta_basis"] == "last_24h"
    assert "240 places" in out["eta_note"]


def test_zero_rate_gives_no_eta_and_says_why():
    out = discover_eta(places_left=100, searched_24h=0, searched_today=0, quota_out=False)
    assert out["eta_hours"] is None
    assert out["eta_basis"] == ""
    assert out["eta_note"].startswith("No place searched in the last 24 hours")


def test_quota_out_uses_todays_rate_and_says_when_searches_resume():
    out = discover_eta(places_left=1200, searched_24h=500, searched_today=120, quota_out=True)
    # Today's 120 searches are the whole day's allowance: 120 a day = 5 an hour, 1,200 left = 10 days.
    assert out["rate_per_hour"] == 5.0
    assert out["eta_hours"] == 240.0
    assert out["eta_basis"] == "today"
    assert "today's rate" in out["eta_note"]
    assert "midnight Pacific" in out["eta_note"]


def test_quota_out_with_nothing_searched_today_gives_no_eta():
    out = discover_eta(places_left=1200, searched_24h=500, searched_today=0, quota_out=True)
    assert out["eta_hours"] is None
    assert out["rate_per_hour"] == 0.0
    assert "midnight Pacific" in out["eta_note"]


def test_long_eta_is_reported_as_it_is():
    # The 2026-12-18 national figures: 84,415 places not searched, 126 searched today with the quota used up.
    out = discover_eta(places_left=84415, searched_24h=215, searched_today=126, quota_out=True)
    assert out["eta_hours"] == pytest.approx(84415 / 126 * 24, rel=1e-3)
    assert out["eta_hours"] / 24 > 365


def test_nothing_left_is_done():
    out = discover_eta(places_left=0, searched_24h=0, searched_today=0, quota_out=True)
    assert out["eta_hours"] == 0.0
    assert out["eta_basis"] == "done"


def test_apply_fills_only_discover_rows():
    payload = {
        "stage_report": {
            "rows": [
                {"scope": "ALL", "stage": "discover", "not_searched": 48, "searched_24h": 24, "searched_today": 3},
                {"scope": "ALL", "stage": "transcripts", "done": 1, "total": 2},
            ]
        }
    }
    apply_discover_eta(payload, quota_out=False)
    disc, tx = payload["stage_report"]["rows"]
    assert disc["eta_hours"] == 48.0 and disc["eta_basis"] == "last_24h"
    assert "eta_hours" not in tx
    assert apply_discover_eta({}, quota_out=True) == {}


_LOG = """\
2026-12-18 10:11:16.952 | INFO     | scrapers.youtube.youtube_channel_discovery:discover_channels:255 - Discovering YouTube channels for Concho Elementary District (4160), AZ
2026-12-18 10:12:54.005 | WARNING  | __main__:discover_channels:966 - Not marking Concho Elementary District (4160) as channel-checked: its YouTube API search was skipped (quota)
2026-12-18 10:12:54.006 | INFO     | scrapers.youtube.youtube_channel_discovery:discover_channels:255 - Discovering YouTube channels for Congress Elementary District (4479), AZ
2026-12-18 10:15:39.491 | INFO     | scrapers.youtube.youtube_channel_discovery:discover_channels:255 - Discovering YouTube channels for Continental Elementary District (4416), AZ
2026-12-18 10:17:24.205 | INFO     | __main__:load_candidates_for_state:1059 - Loading candidates for AZ
"""


def test_log_pace_gives_seconds_per_place_and_the_last_place_finished():
    out = discover_log_pace(_LOG.splitlines())
    # Gaps 97.05 s and 165.485 s: the median of two is their mean.
    assert out["seconds_per_place"] == pytest.approx(131.3, abs=0.1)
    assert out["last_place"] == "Congress Elementary District (4479), AZ"
    assert out["last_place_at"] == "2026-12-18 10:15:39.491"


def test_log_pace_with_one_place_has_no_pace_yet():
    out = discover_log_pace(_LOG.splitlines()[:2])
    assert out == {"seconds_per_place": None, "last_place": "", "last_place_at": ""}


def test_log_pace_skips_pauses_of_an_hour_or_more():
    lines = [
        "2026-12-18 01:00:00.000 | INFO | x - Discovering YouTube channels for A, AL",
        "2026-12-18 05:00:00.000 | INFO | x - Discovering YouTube channels for B, AL",
        "2026-12-18 05:01:00.000 | INFO | x - Discovering YouTube channels for C, AL",
    ]
    assert discover_log_pace(lines)["seconds_per_place"] == 60.0


def _write_log(tmp_path: Path, when: datetime) -> Path:
    stamp = when.strftime("%Y-%m-%d %H:%M:%S.000")
    log = tmp_path / "launch_discover_20261218_070609.log"
    log.write_text(
        f"{stamp} | WARNING  | __main__:discover_channels:966 - Not marking X as channel-checked: "
        "its YouTube API search was skipped (quota)\n",
        encoding="utf-8",
    )
    return log


def test_quota_out_today_reads_a_fresh_log(tmp_path, monkeypatch):
    from api.routes import batch_jobs as routes

    log = _write_log(tmp_path, datetime.now())
    monkeypatch.setattr(routes, "_latest_launch_log", lambda step: log)
    assert routes._discover_quota_out_today() is True


def test_quota_out_is_ignored_from_an_earlier_quota_day(tmp_path, monkeypatch):
    from api.routes import batch_jobs as routes

    log = _write_log(tmp_path, datetime.now() - timedelta(days=2))
    monkeypatch.setattr(routes, "_latest_launch_log", lambda step: log)
    assert routes._discover_quota_out_today() is False
    monkeypatch.setattr(routes, "_latest_launch_log", lambda step: None)
    assert routes._discover_quota_out_today() is False


def test_stage_report_counts_searches_per_window():
    src = inspect.getsource(bj.pipeline_stage_report)
    assert "AS searched_24h" in src and "AS searched_today" in src
    assert "_MIDNIGHT_PACIFIC_SQL" in src
    assert "America/Los_Angeles" in bj._MIDNIGHT_PACIFIC_SQL


def test_response_models_carry_the_new_fields():
    from api.routes.batch_jobs import LaunchStepStatus, StageReportRow

    row = StageReportRow(scope="ALL", stage="discover", eta_hours=12.5, rate_per_hour=2.0, eta_basis="today")
    assert row.eta_hours == 12.5 and row.searched_today == 0
    step = LaunchStepStatus(step="discover", seconds_per_place=97.0, last_place="A, AZ")
    assert step.seconds_per_place == 97.0
