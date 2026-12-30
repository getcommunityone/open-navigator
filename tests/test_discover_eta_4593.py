"""#4593: Discover's pace and ETA on the batch-jobs page, and the log pace for a running Discover."""

from __future__ import annotations

import inspect
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from api.batch_jobs import batch_job_db as bj
from api.batch_jobs.discover_eta import apply_discover_eta, discover_eta, discover_log_pace


def test_normal_pace_uses_the_last_24_hours():
    out = discover_eta(places_left=4800, searched_24h=240, quota_out=False)
    assert out["rate_per_hour"] == 10.0
    assert out["eta_hours"] == 480.0
    assert out["eta_basis"] == "last_24h"
    assert "240 places" in out["eta_note"]
    assert "midnight Pacific" not in out["eta_note"]


def test_zero_rate_gives_no_eta_and_says_why():
    out = discover_eta(places_left=100, searched_24h=0, quota_out=False)
    assert out["eta_hours"] is None
    assert out["eta_basis"] == ""
    assert out["eta_note"].startswith("No place searched in the last 24 hours")


def test_quota_out_keeps_the_24h_pace_and_says_when_searches_resume():
    out = discover_eta(places_left=1200, searched_24h=500, quota_out=True)
    # The 24-hour window holds today's, so it is the day's pace even with today's searches used up:
    # 500 a day = 20.83 an hour, 1,200 left = 57.6 hours. Only the note changes.
    assert out["rate_per_hour"] == pytest.approx(20.83, abs=0.01)
    assert out["eta_hours"] == 57.6
    assert out["eta_basis"] == "last_24h"
    assert "last 24 hours' rate (500 places)" in out["eta_note"]
    assert "midnight Pacific" in out["eta_note"]
    assert out["eta_hours"] == discover_eta(1200, 500, quota_out=False)["eta_hours"]


def test_quota_out_with_nothing_searched_in_24h_gives_no_eta():
    out = discover_eta(places_left=1200, searched_24h=0, quota_out=True)
    assert out["eta_hours"] is None
    assert out["rate_per_hour"] == 0.0
    assert "midnight Pacific" in out["eta_note"]


def test_long_eta_is_reported_as_it_is():
    # Local warehouse, 2026-12-18 10:58 CST: 84,415 places not searched, 216 searched in the last 24 hours
    # (131 since midnight Pacific, which would understate the pace), searches used up.
    out = discover_eta(places_left=84415, searched_24h=216, quota_out=True)
    assert out["eta_hours"] == pytest.approx(84415 / 216 * 24, rel=1e-3)
    assert 365 < out["eta_hours"] / 24 < 400


def test_nothing_left_is_done():
    out = discover_eta(places_left=0, searched_24h=0, quota_out=True)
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
    assert "working on this state" not in disc["eta_note"]
    assert "eta_hours" not in tx
    assert apply_discover_eta({}, quota_out=True) == {}


def test_a_state_eta_says_it_assumes_the_run_comes_back():
    payload = {"stage_report": {"rows": [{"scope": "AZ", "stage": "discover", "not_searched": 48, "searched_24h": 24}]}}
    apply_discover_eta(payload, quota_out=False)
    row = payload["stage_report"]["rows"][0]
    assert row["eta_hours"] == 48.0
    assert row["eta_note"].endswith("Assumes the run is working on this state.")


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

    row = StageReportRow(scope="ALL", stage="discover", eta_hours=12.5, rate_per_hour=2.0, eta_basis="last_24h")
    assert row.eta_hours == 12.5 and row.searched_today == 0
    step = LaunchStepStatus(step="discover", seconds_per_place=97.0, last_place="A, AZ")
    assert step.seconds_per_place == 97.0


def test_split_site_and_search_counts_and_etas_4686():
    src = inspect.getsource(bj.pipeline_stage_report)
    assert "AS site_checked" in src and "AS waiting_for_search" in src and "AS site_checked_24h" in src
    payload = {
        "stage_report": {
            "rows": [
                {
                    "scope": "ALL",
                    "stage": "discover",
                    "total": 1000,
                    "not_searched": 600,
                    "searched_24h": 240,
                    "site_checked": 400,
                    "waiting_for_search": 120,
                    "site_checked_24h": 200,
                }
            ]
        }
    }
    apply_discover_eta(payload, quota_out=False)
    row = payload["stage_report"]["rows"][0]
    assert row["site_eta_hours"] == pytest.approx(600 / (200 / 24.0), abs=0.1)
    assert row["search_eta_hours"] == pytest.approx(120 / (240 / 24.0), abs=0.1)


def test_the_pace_is_over_every_place_not_the_filters_own_5149():
    """4 big cities left read as 16 hours, because only 6 big cities were checked that day."""
    row = {
        "scope": "ALL", "stage": "discover", "total": 318, "not_searched": 4, "searched_24h": 6,
        "site_checked": 314, "waiting_for_search": 0, "site_checked_24h": 6,
        "pace_search_24h": 4721, "pace_site_24h": 2400,
    }
    apply_discover_eta({"stage_report": {"rows": [row]}}, quota_out=False)
    assert row["site_eta_hours"] == 0.0  # 4 places at 100 an hour
    # 4,721 was one day's VidNavigator credits: the pace counts on the 2,100 searches a day the keys allow (#5657).
    assert row["rate_per_hour"] == 87.5
    assert row["eta_note"] == "At the 2,100 YouTube searches a day our keys allow."


def test_the_finish_date_uses_the_limit_youtube_raised_5657():
    """2,268 places searched on 2026-12-30 with 58,073 left is 28 days, not the 290 that 200 a day gave."""
    row = {"scope": "ALL", "stage": "discover", "total": 91767, "not_searched": 58073, "pace_search_24h": 2268}
    apply_discover_eta({"stage_report": {"rows": [row]}}, quota_out=False)
    assert row["eta_hours"] / 24 == pytest.approx(27.7, abs=0.1)


def test_too_few_checks_give_no_eta_5149():
    out = discover_eta(places_left=4, searched_24h=6, quota_out=False)
    assert out["eta_hours"] is None and out["eta_note"].startswith("Only 6 searched")


def test_with_searches_used_up_the_eta_waits_for_midnight_pacific_5149():
    from datetime import UTC

    from api.batch_jobs.discover_eta import hours_until_searches_resume

    # 15:30 Central on 2026-12-23 is 13:30 Pacific.
    assert hours_until_searches_resume(datetime(2026, 12, 23, 21, 30, tzinfo=UTC)) == 10.5
    assert discover_eta(3, 240, quota_out=True, resume_in=10.5)["eta_hours"] == 10.5


def test_a_channel_with_no_recent_meetings_is_counted_apart_5149():
    src = inspect.getsource(bj.pipeline_stage_report)
    assert "AS needs_channel" in src
    assert "failed - searched_none - needs_channel" in src
