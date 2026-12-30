"""The daily brief's "Local news" line (#5673): when the job last ran, what it added, and a missed night."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest
from core_lib.notify import daily_brief

NOW = datetime(2026, 12, 30, 13, 5, tzinfo=UTC)


def _runs(tmp_path, *runs: dict) -> None:
    folder = tmp_path / "news_nightly"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "runs.jsonl").write_text("".join(json.dumps(r) + "\n" for r in runs), encoding="utf-8")


def _run(hours_ago: float, status: str = "ok", **kw) -> dict:
    stamp = (NOW - timedelta(hours=hours_ago)).isoformat()
    return {"started_at": stamp, "finished_at": stamp, "status": status, "new_from_feeds": 40, "new_from_archive": 2,
            **kw}


def test_the_brief_says_when_local_news_ran_and_what_it_added(tmp_path):
    _runs(tmp_path, _run(3))
    msg = daily_brief.build_message(tmp_path, now=NOW)
    assert "Local news: last ran 3h ago, 42 new headlines." in msg
    assert "You need to: nothing" in msg and not daily_brief.news_overdue(tmp_path, NOW)


def test_a_job_that_has_never_run_is_named_but_raises_no_alarm(tmp_path):
    msg = daily_brief.build_message(tmp_path, now=NOW)
    assert "Local news: no run recorded yet." in msg and "You need to: nothing" in msg


@pytest.mark.parametrize(
    "runs",
    [
        [_run(27)],  # the job stopped running
        [_run(51), _run(27, "failed", failed_step="build"), _run(3, "failed", failed_step="feeds")],
        [_run(3, "failed", failed_step="feeds")],  # never a good run
        [_run(27), _run(3, "skipped", failed_step="build")],
    ],
)
def test_no_good_run_in_over_26_hours_is_said_first(tmp_path, runs):
    _runs(tmp_path, *runs)
    assert daily_brief.news_overdue(tmp_path, NOW)
    msg = daily_brief.build_message(tmp_path, now=NOW)
    assert msg.splitlines()[0] == "Local news: no good run in over 26 hours."
    assert "You need to: ask Claude why, and to fix it" in msg


def test_one_failed_night_after_a_recent_good_one_is_named_in_the_line(tmp_path):
    _runs(tmp_path, _run(25), _run(1, "failed", failed_step="build", new_from_feeds=None, new_from_archive=None))
    msg = daily_brief.build_message(tmp_path, now=NOW)
    assert "Local news: last ran 1h ago and failed at the build step, 0 new headlines." in msg
    assert "You need to: nothing" in msg


def test_a_problem_at_the_internet_archive_is_passed_on(tmp_path):
    _runs(tmp_path, _run(3, archive_problem="no finished scheduled run yet"))
    assert "Internet Archive: no finished scheduled run yet." in daily_brief.build_message(tmp_path, now=NOW)


def test_the_brief_sends_an_urgent_alert_for_a_missed_night(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(daily_brief.ntfy, "needs_you", lambda title, body, **_kw: sent.append(title) or True)
    monkeypatch.setattr(daily_brief.ntfy, "daily", lambda body, **_kw: pytest.fail("sent quietly"))
    monkeypatch.setattr(daily_brief, "urgent_is_due", lambda *_a: True)
    _runs(tmp_path, {"started_at": "2026-01-01T00:00:00+00:00", "finished_at": "2026-01-01T00:00:00+00:00",
                     "status": "ok"})
    assert daily_brief.main(["--root", str(tmp_path), "--no-pipeline", "--no-screenshot"]) == 0
    assert sent == ["Local news: a night was missed"]
