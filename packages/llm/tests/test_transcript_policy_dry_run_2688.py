"""#2688: ``--dry-run --video-id`` makes no model call and writes no file; single-video mode
reads the title and meeting date from the bronze row when the flags are left out.

Offline: the database lookup, the key check and every LLM entry point are stubbed. No network, no key, no billing.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from llm.gemini import meeting_transcript_policy as mtp
from llm.gemini.browser_policy_analysis import VideoRow

VIDEO_ID = "abcDEF12345"
JID = "tuscaloosa_0177256"


def _bronze_row(**over: object) -> VideoRow:
    base = {
        "video_id": VIDEO_ID,
        "video_url": f"https://www.youtube.com/watch?v={VIDEO_ID}",
        "title": "City Council Meeting",
        "last_updated": None,
        "event_date": "2026-12-01",
        "audio_file_path": None,
        "jurisdiction_id": JID,
        "channel_id": "UC74dczS0B3MhDhUHp2ZGRPA",
    }
    base.update(over)
    return VideoRow(**base)  # type: ignore[arg-type]


def _args(tmp_path: Path, *extra: str):
    return mtp.build_parser().parse_args(
        [
            "--video-id",
            VIDEO_ID,
            "--jurisdiction-id",
            JID,
            "--state",
            "AL",
            "--model",
            "claude-haiku-5-5",
            "--persist-bronze",
            "--no-speaker-hints",
            "--output-dir",
            str(tmp_path / "out"),
            *extra,
        ]
    )


def _boom(*_a: object, **_k: object):
    raise AssertionError("no model call, key check or analysis may run here")


@pytest.fixture
def offline(monkeypatch):
    """Stub the database lookup and fail loudly on any LLM entry point."""
    calls: dict[str, list] = {"fetch_videos": [], "process": []}

    def fake_fetch(db_url, jurisdiction_id, **kw):
        calls["fetch_videos"].append((jurisdiction_id, kw))
        return [_bronze_row()]

    monkeypatch.setattr(
        mtp, "_database_url", lambda explicit=None: "postgresql://stub/none"
    )
    monkeypatch.setattr(mtp, "fetch_videos", fake_fetch)
    monkeypatch.setattr(mtp, "call_gemini_text", _boom)
    monkeypatch.setattr(mtp, "ensure_valid_gemini_api_key", _boom)
    monkeypatch.setattr(mtp, "_db_events_enabled", lambda _args: False)
    # The spending budget (#3031) has its own tests; here every call fits.
    monkeypatch.setattr(mtp, "budget_stop_reason", lambda *_a, **_k: None)
    return calls


def test_dry_run_with_video_id_makes_no_model_call_and_writes_nothing(
    monkeypatch, tmp_path, capsys, offline
) -> None:
    monkeypatch.setattr(mtp, "process_one_video", _boom)
    mtp.run_pipeline(_args(tmp_path, "--dry-run"))

    out = capsys.readouterr().out
    assert VIDEO_ID in out
    # The planned file is named from the bronze row's date and title, not unknown-date_untitled.
    assert "2026-12-01_City_Council_Meeting.json" in out
    assert "unknown-date" not in out
    assert not (tmp_path / "out").exists(), (
        "dry run must not create the output folder or any file"
    )

    # The printed path is the one a real run saves to (same helper save_transcript_policy_output uses).
    real = mtp.analysis_cache_path(
        (tmp_path / "out").resolve(),
        JID,
        title="City Council Meeting",
        event_date="2026-12-01",
        state_code="AL",
        channel_id="UC74dczS0B3MhDhUHp2ZGRPA",
        video_id=VIDEO_ID,
    )
    assert f"analysis file: {real}" in out


def test_video_id_takes_title_and_date_from_the_bronze_row(
    monkeypatch, tmp_path, offline
) -> None:
    seen: list[VideoRow] = []
    monkeypatch.setattr(
        mtp, "process_one_video", lambda video, *a, **k: seen.append(video)
    )
    monkeypatch.setattr(mtp, "uses_no_gemini_key", lambda *_a: True)

    mtp.run_pipeline(_args(tmp_path))

    assert len(seen) == 1
    assert seen[0].title == "City Council Meeting"
    assert seen[0].event_date == "2026-12-01"
    assert seen[0].channel_id == "UC74dczS0B3MhDhUHp2ZGRPA"
    assert offline["fetch_videos"][0][0] == JID
    assert offline["fetch_videos"][0][1]["video_id"] == VIDEO_ID


def test_flags_win_over_the_bronze_row(monkeypatch, tmp_path, offline) -> None:
    seen: list[VideoRow] = []
    monkeypatch.setattr(
        mtp, "process_one_video", lambda video, *a, **k: seen.append(video)
    )
    monkeypatch.setattr(mtp, "uses_no_gemini_key", lambda *_a: True)

    mtp.run_pipeline(
        _args(tmp_path, "--title", "Work Session", "--event-date", "2026-11-30")
    )

    assert seen[0].title == "Work Session"
    assert seen[0].event_date == "2026-11-30"


def test_a_failed_bronze_lookup_falls_back_to_the_flags(
    monkeypatch, tmp_path, offline
) -> None:
    def broken(*_a: object, **_k: object):
        raise RuntimeError("no database here")

    seen: list[VideoRow] = []
    monkeypatch.setattr(mtp, "fetch_videos", broken)
    monkeypatch.setattr(
        mtp, "process_one_video", lambda video, *a, **k: seen.append(video)
    )
    monkeypatch.setattr(mtp, "uses_no_gemini_key", lambda *_a: True)

    mtp.run_pipeline(_args(tmp_path, "--title", "Work Session"))

    assert seen[0].title == "Work Session"
    assert seen[0].event_date is None
