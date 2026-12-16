"""One still frame per non-YouTube meeting recording (#3500): no network, no ffmpeg."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from ingestion.meetings import thumbnails as t

MP4 = "https://archive.org/download/council-2026-05-12/council.mp4"


def media(url: str) -> t.Probe:
    return t.Probe(206, "video/mp4", b"\x00\x00\x00 ftypisom")


def writes_frame(cmd: list[str]) -> int:
    Path(cmd[-1]).write_bytes(b"\xff\xd8jpeg")
    return 0


def test_youtube_is_skipped_without_a_fetch():
    def no_fetch(url):
        raise AssertionError("fetched")

    with pytest.raises(t.Skip):
        t.check_url("https://www.youtube.com/watch?v=abc", no_fetch)
    with pytest.raises(t.Skip):
        t.check_url("https://youtu.be/abc", no_fetch)


@pytest.mark.parametrize("status", [401, 403, 429])
def test_refusal_stops(status):
    with pytest.raises(t.StopFetch):
        t.check_url(MP4, lambda u: t.Probe(status, "text/html", b""))


def test_bot_check_page_stops():
    page = b"<html><title>Just a moment...</title></html>"
    with pytest.raises(t.StopFetch):
        t.check_url(MP4, lambda u: t.Probe(200, "text/html; charset=utf-8", page))


def test_ordinary_web_page_is_skipped_not_stopped():
    page = b"<html><a href='/login'>Log in</a> Council video player</html>"
    with pytest.raises(t.Skip):
        t.check_url(MP4, lambda u: t.Probe(200, "text/html", page))


def test_ffmpeg_command_names_us_and_takes_one_frame(tmp_path):
    cmd = t.ffmpeg_command(MP4, tmp_path / "m.jpg", 120)
    assert cmd[0] == "ffmpeg"
    assert "open-navigator" in cmd[cmd.index("-user_agent") + 1]
    assert cmd[cmd.index("-frames:v") + 1] == "1"
    # seek before -i so ffmpeg reads only around the offset
    assert cmd.index("-ss") < cmd.index("-i")


def test_capture_writes_frame_and_row(tmp_path):
    row = t.capture("ocd-event-1", MP4, tmp_path, fetch=media, run=writes_frame)
    assert row == {
        "meeting_id": "ocd-event-1",
        "source_url": MP4,
        "frame_path": str(tmp_path / "ocd-event-1.jpg"),
    }
    assert (tmp_path / "ocd-event-1.jpg").read_bytes().startswith(b"\xff\xd8")


def test_capture_once(tmp_path):
    (tmp_path / "m1.jpg").write_bytes(b"\xff\xd8")

    def no_fetch(url):
        raise AssertionError("fetched again")

    assert t.capture("m1", MP4, tmp_path, fetch=no_fetch, run=writes_frame) is None


def test_short_recording_falls_back_to_first_seconds(tmp_path):
    calls: list[str] = []

    def run(cmd):
        calls.append(cmd[cmd.index("-ss") + 1])
        return 1 if len(calls) == 1 else writes_frame(cmd)

    assert t.capture("m2", MP4, tmp_path, fetch=media, run=run) is not None
    assert calls == ["120", "5"]


def test_no_frame_is_a_skip_and_leaves_nothing(tmp_path):
    with pytest.raises(t.Skip):
        t.capture("m3", MP4, tmp_path, fetch=media, run=lambda cmd: 1)
    assert not (tmp_path / "m3.jpg").exists()


def test_unsafe_meeting_id_never_becomes_a_path(tmp_path):
    with pytest.raises(t.Skip):
        t.capture("../../etc/passwd", MP4, tmp_path, fetch=media, run=writes_frame)


def test_batch_pauses_between_fetches_and_stops_on_refusal(tmp_path):
    saved, slept = [], []

    def fetch(url):
        return t.Probe(429, "", b"") if url.endswith("c.mp4") else media(url)

    items = [
        ("a", MP4),
        ("b", MP4.replace("council", "b")),
        ("c", "https://x.gov/c.mp4"),
        ("d", MP4),
    ]
    counts = t.batch(
        items,
        tmp_path,
        save=saved.append,
        fetch=fetch,
        run=writes_frame,
        sleep=slept.append,
        delay_seconds=5,
    )
    assert counts == {"captured": 2, "already": 0, "skipped": 0, "stopped": 1}
    assert [r["meeting_id"] for r in saved] == ["a", "b"]
    assert slept == [5, 5]
    assert not (tmp_path / "d.jpg").exists()


def test_batch_limit_counts_fetches(tmp_path):
    items = [(f"m{i}", MP4) for i in range(5)]
    counts = t.batch(
        items, tmp_path, fetch=media, run=writes_frame, sleep=lambda s: None, limit=2
    )
    assert counts["captured"] == 2


def test_read_jsonl():
    lines = [
        json.dumps({"meeting_id": 7, "source_url": MP4}),
        "",
        json.dumps({"meeting_id": "x", "source_url": MP4}),
    ]
    assert t.read_jsonl(lines) == [("7", MP4), ("x", MP4)]


def test_bronze_table_matches_contract():
    for col in (
        "meeting_id text PRIMARY KEY",
        "source_url text",
        "frame_path text",
        "captured_at timestamptz",
    ):
        assert col in t.DDL
    assert "bronze.bronze_meeting_thumbnail" in t.DDL
