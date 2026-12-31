"""The daily brief's "Meeting sites" line (#5725): what the nightly read brought in, and a missed night."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest
from core_lib.notify import daily_brief

NOW = datetime(2026, 12, 30, 13, 5, tzinfo=UTC)


def _runs(tmp_path, *runs: dict) -> None:
    folder = tmp_path / "platform_nightly"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "runs.jsonl").write_text("".join(json.dumps(r) + "\n" for r in runs), encoding="utf-8")


def _run(hours_ago: float, status: str = "ok", **kw) -> dict:
    stamp = (NOW - timedelta(hours=hours_ago)).isoformat()
    return {"started_at": stamp, "finished_at": stamp, "status": status, "portals_read": 1204,
            "agenda_links_new": 312, "minutes_links_new": 88, "meetings_new": 1050, "portals_left": 0, **kw}


def test_the_brief_says_how_many_sites_were_read_and_what_came_in(tmp_path):
    _runs(tmp_path, _run(5))
    msg = daily_brief.build_message(tmp_path, now=NOW)
    assert ("Meeting sites: last ran 5h ago, read 1,204 sites: 312 new agendas, 88 new minutes, "
            "1,050 new meetings.") in msg
    assert "still due" not in msg and "You need to: nothing" in msg


def test_the_files_read_are_counted_when_the_night_counted_them(tmp_path):
    _runs(tmp_path, _run(5, files_read=3100))
    assert "Read 3,100 agenda and minutes files." in daily_brief.build_message(tmp_path, now=NOW)


def test_sites_left_for_another_night_are_counted(tmp_path):
    _runs(tmp_path, _run(5, portals_left=2400))
    assert "2,400 sites are still due." in daily_brief.build_message(tmp_path, now=NOW)


def test_it_sits_beside_the_local_news_line(tmp_path):
    _runs(tmp_path, _run(5))
    msg = daily_brief.build_message(tmp_path, now=NOW)
    assert "Local news: no run recorded yet. Meeting sites: last ran" in msg


def test_a_job_that_has_never_run_is_named_but_raises_no_alarm(tmp_path):
    msg = daily_brief.build_message(tmp_path, now=NOW)
    assert "Meeting sites: no run recorded yet." in msg and "You need to: nothing" in msg
    assert not daily_brief.platforms_overdue(tmp_path, NOW)


@pytest.mark.parametrize(("status", "step"), [("failed", "read"), ("skipped", "build")])
def test_a_failed_or_skipped_night_says_so(tmp_path, status, step):
    _runs(tmp_path, _run(25), _run(1, status, failed_step=step))
    msg = daily_brief.build_message(tmp_path, now=NOW)
    assert f"Meeting sites: last ran 1h ago and {status} at the {step} step, read 1,204 sites" in msg
    assert "You need to: nothing" in msg


def test_a_night_that_never_read_gives_no_numbers(tmp_path):
    _runs(tmp_path, _run(1, "failed", failed_step="read", portals_read=None))
    assert "failed at the read step, no count of what was read." in daily_brief.build_message(tmp_path, now=NOW)


def test_no_good_run_in_over_26_hours_is_said_first(tmp_path):
    _runs(tmp_path, _run(27))
    msg = daily_brief.build_message(tmp_path, now=NOW)
    assert msg.splitlines()[0] == "Meeting sites: no good run in over 26 hours."
    assert "You need to: ask Claude why, and to fix it" in msg


def test_the_brief_sends_an_urgent_alert_for_a_missed_night(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(daily_brief.ntfy, "needs_you", lambda title, body, **_kw: sent.append(title) or True)
    monkeypatch.setattr(daily_brief.ntfy, "daily", lambda body, **_kw: pytest.fail("sent quietly"))
    monkeypatch.setattr(daily_brief, "urgent_is_due", lambda *_a: True)
    _runs(tmp_path, {"started_at": "2026-01-01T00:00:00+00:00", "finished_at": "2026-01-01T00:00:00+00:00",
                     "status": "ok"})
    assert daily_brief.main(["--root", str(tmp_path), "--no-pipeline", "--no-screenshot"]) == 0
    assert sent == ["Meeting sites: a night was missed"]


def test_refusals_and_a_platform_that_stopped_answering_are_said(tmp_path):
    _runs(tmp_path, _run(5, portals_refused=10, platforms_stopped=["civicplus_agenda_center"],
                         platforms_waiting=["legistar", "vimeo"]))
    msg = daily_brief.build_message(tmp_path, now=NOW)
    assert ("10 sites refused us. Stopped asking for the night: CivicPlus. "
            "Not asked, refused us lately: Legistar, Vimeo.") in msg
    _runs(tmp_path, _run(5, portals_refused=1))
    msg = daily_brief.build_message(tmp_path, now=NOW)
    assert "1 site refused us." in msg and "Stopped asking" not in msg and "Not asked" not in msg


def test_the_job_is_among_the_units_checked_for_running_now(tmp_path):
    assert "platform-nightly.service" in daily_brief._DEFAULT_UNITS
    _runs(tmp_path, _run(5))
    assert "Running now." in daily_brief._platform_line(tmp_path, NOW, active_units={"platform-nightly.service"})
