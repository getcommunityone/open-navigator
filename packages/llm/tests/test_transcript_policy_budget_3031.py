"""#3031: ``meeting_transcript_policy`` asks the spending budget before every meeting's Part 1 call.

Offline: the budget check, the bronze lookup and every LLM entry point are stubbed. No network, no key, no billing.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from types import SimpleNamespace

import pytest
from llm.gemini import meeting_transcript_policy as mtp
from llm.gemini.browser_policy_analysis import VideoRow

JID = "tuscaloosa_0177256"


def _video(vid: str) -> VideoRow:
    return VideoRow(
        video_id=vid,
        video_url=f"https://www.youtube.com/watch?v={vid}",
        title="City Council Meeting",
        last_updated=None,
        event_date="2026-12-01",
        audio_file_path=None,
        jurisdiction_id=JID,
        channel_id="UC74dczS0B3MhDhUHp2ZGRPA",
    )  # type: ignore[call-arg]


class Check:
    """A fake ``check_budget``: allows the first ``allow`` calls, then refuses."""

    def __init__(self, allow: int) -> None:
        self.allow = allow
        self.calls: list[dict] = []

    def __call__(self, **kw):
        self.calls.append(kw)
        ok = len(self.calls) <= self.allow
        return SimpleNamespace(allowed=ok, reason="within budget" if ok else "skipped: daily budget 0")


def test_paid_model_is_checked_with_the_part1_stage():
    check = Check(allow=1)
    args = argparse.Namespace(model="claude-haiku-5-5", transcript_only=False)
    assert mtp.budget_stop_reason(args, check=check) is None
    assert check.calls == [{"model": "claude-haiku-5-5", "stage": "part1"}]
    assert mtp.budget_stop_reason(args, check=check) == "skipped: daily budget 0"


def test_no_check_when_nothing_is_sent_or_the_model_is_gemini():
    check = Check(allow=0)
    assert mtp.budget_stop_reason(argparse.Namespace(model="claude-haiku-5-5", transcript_only=True), check=check) is None
    assert mtp.budget_stop_reason(argparse.Namespace(model="gemini-3-flash", transcript_only=False), check=check) is None
    assert check.calls == []


def test_default_budget_zero_refuses_a_paid_model(monkeypatch, tmp_path):
    # The real check: no LLM_DAILY_BUDGET_USD means 0, and at 0 no paid model is called.
    monkeypatch.delenv("LLM_DAILY_BUDGET_USD", raising=False)
    monkeypatch.delenv("LLM_BUDGET_USD_PART1", raising=False)
    monkeypatch.setenv("LLM_USAGE_LOG_DIR", str(tmp_path))
    reason = mtp.budget_stop_reason(argparse.Namespace(model="claude-haiku-5-5", transcript_only=False))
    assert reason is not None and "budget 0" in reason


@pytest.fixture
def run_args(tmp_path: Path):
    return mtp.build_parser().parse_args(
        [
            "--from-bronze",
            "--jurisdiction-id", JID,
            "--state", "AL",
            "--model", "claude-haiku-5-5",
            "--no-speaker-hints",
            "--output-dir", str(tmp_path / "out"),
        ]
    )


def test_the_run_stops_at_the_first_meeting_that_does_not_fit(monkeypatch, run_args):
    videos = [_video("aaaaaaaaaaa"), _video("bbbbbbbbbbb"), _video("ccccccccccc")]
    done: list[str] = []
    check = Check(allow=2)
    monkeypatch.setattr(mtp, "select_bronze_videos", lambda *a, **k: videos)
    monkeypatch.setattr(mtp, "iter_videos_to_analyze", lambda vids, *a, **k: iter(vids))
    monkeypatch.setattr(mtp, "process_one_video", lambda video, *a, **k: done.append(video.video_id))
    monkeypatch.setattr("llm.usage.budget.check_budget", check)
    monkeypatch.setattr(mtp, "_database_url", lambda explicit=None: "postgresql://stub/none")
    monkeypatch.setattr(mtp, "fetch_videos", lambda *a, **k: videos)
    monkeypatch.setattr(mtp, "uses_no_gemini_key", lambda *_a: True)
    monkeypatch.setattr(mtp, "_db_events_enabled", lambda _args: False)

    mtp.run_pipeline(run_args)  # returns normally: a budget stop is a clean end, not an error

    assert done == ["aaaaaaaaaaa", "bbbbbbbbbbb"]
    assert len(check.calls) == 3
