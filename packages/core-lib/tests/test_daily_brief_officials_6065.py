"""The daily brief's "Council lists" line (#6065): when they were last read, and a missed night."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest
from core_lib.notify import daily_brief

NOW = datetime(2027, 1, 2, 13, 5, tzinfo=UTC)


def _runs(tmp_path, *runs: dict) -> None:
    folder = tmp_path / "officials_nightly"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "runs.jsonl").write_text("".join(json.dumps(r) + "\n" for r in runs), encoding="utf-8")


def _run(hours_ago: float, status: str = "ok", **kw) -> dict:
    stamp = (NOW - timedelta(hours=hours_ago)).isoformat()
    return {"started_at": stamp, "finished_at": stamp, "status": status, "places_read": 1300, "councils_read": 420, **kw}


def test_the_brief_says_how_many_councils_were_read(tmp_path):
    _runs(tmp_path, _run(5))
    msg = daily_brief.build_message(tmp_path, now=NOW)
    assert "Council lists: last ran 5h ago, read 420 councils on 1,300 websites." in msg and "You need to: nothing" in msg


def test_a_failed_night_and_refusals_are_said(tmp_path):
    _runs(tmp_path, _run(25), _run(1, "failed", failed_step="archive", refused=1))
    msg = daily_brief.build_message(tmp_path, now=NOW)
    assert "last ran 1h ago and failed at the archive step" in msg and "1 website refused us." in msg


def test_a_changed_council_asks_for_a_rebuild(tmp_path):
    _runs(tmp_path, _run(5, councils_changed=1))
    assert "1 council changed: rebuild the officials tables." in daily_brief.build_message(tmp_path, now=NOW)


def test_a_job_that_has_never_run_raises_no_alarm(tmp_path):
    msg = daily_brief.build_message(tmp_path, now=NOW)
    assert "Council lists: no run recorded yet." in msg and not daily_brief.officials_overdue(tmp_path, NOW)


def test_no_good_run_in_over_26_hours_is_said_first(tmp_path):
    _runs(tmp_path, _run(27), _run(3, "failed", failed_step="build"))
    assert daily_brief.build_message(tmp_path, now=NOW).splitlines()[0] == "Council lists: no good run in over 26 hours."


def test_a_missed_night_sends_an_urgent_alert(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(daily_brief.ntfy, "needs_you", lambda title, body, **_kw: sent.append(title) or True)
    monkeypatch.setattr(daily_brief.ntfy, "daily", lambda body, **_kw: pytest.fail("sent quietly"))
    monkeypatch.setattr(daily_brief, "urgent_is_due", lambda *_a: True)
    _runs(tmp_path, {**_run(0), "finished_at": "2026-01-01T00:00:00+00:00"})
    assert daily_brief.main(["--root", str(tmp_path), "--no-pipeline", "--no-screenshot"]) == 0
    assert sent == ["Council lists: a night was missed"]


def test_the_job_is_watched():
    assert "officials-nightly.service" in daily_brief._DEFAULT_UNITS
