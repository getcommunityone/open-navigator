"""The still frames of Reels clips on a city's own portal (#6055): no network, no ffmpeg, no database."""

from __future__ import annotations

import io
import re
from pathlib import Path

import pytest
from PIL import Image
from ingestion.meetings import reel_stills as rs
from ingestion.meetings.thumbnails import Probe, Skip, StopFetch

URL = "https://video.example.org/town/meeting.mp4"
ROOT = Path(__file__).resolve().parents[3]


def _ok(_url: str) -> Probe:
    return Probe(206, "video/mp4", b"")


def _frame(bars: bool = True) -> Image.Image:
    """A 960 x 540 frame: a picture at the left with black to its right, over and under it, as the portal sends it."""
    frame = Image.new("RGB", (960, 540), (4, 4, 4) if bars else (120, 90, 60))
    if bars:
        frame.paste((120, 90, 60), (0, 50, 720, 490))
    return frame


def _writes(frame: Image.Image | None, seen: list | None = None):
    def run(cmd: list[str]) -> int:
        if seen is not None:
            seen.append(cmd)
        if frame is None:
            return 1
        frame.save(cmd[-1], "JPEG", quality=90)
        return 0

    return run


def test_the_frame_is_from_a_few_seconds_into_the_clip_and_names_us():
    seen: list[list[str]] = []
    still = rs.take_still(URL, 3137.2, fetch=_ok, run=_writes(_frame(), seen))
    cmd = seen[0]
    assert cmd[cmd.index("-ss") + 1] == "3140" and "open-navigator" in cmd[cmd.index("-user_agent") + 1]
    assert Image.open(io.BytesIO(still.jpeg)).size == (still.width, still.height)


def test_the_black_bars_are_cut_off_and_a_full_picture_is_left_alone():
    cut = rs.cut_black_bars(_frame())
    assert abs(cut.width - 720) <= 2 and abs(cut.height - 440) <= 2
    assert rs.cut_black_bars(_frame(bars=False)).size == (960, 540)


def test_a_small_second_camera_under_a_black_corner_is_cut_off():
    frame = Image.new("RGB", (960, 540), (4, 4, 4))
    frame.paste((120, 90, 60), (0, 0, 700, 540))
    frame.paste((60, 120, 90), (710, 250, 960, 540))
    cut = rs.cut_black_bars(frame)
    assert abs(cut.width - 700) <= 2 and abs(cut.height - 540) <= 2


def test_a_black_or_nearly_black_frame_is_no_still():
    with pytest.raises(Skip):
        rs.cut_black_bars(Image.new("RGB", (960, 540)))
    logo = Image.new("RGB", (960, 540))
    logo.paste((255, 255, 255), (20, 20, 120, 80))
    with pytest.raises(Skip):
        rs.cut_black_bars(logo)


def test_a_side_of_a_decision_is_cut_to_its_speaker_as_its_reel_is_6095():
    speaker = rs._speaker("windsor-plate-cameras", "for")
    assert speaker is not None and speaker.left > 0.5
    frame = Image.new("RGB", (1920, 1080), (20, 20, 20))
    frame.paste((120, 90, 60), (1000, 0, 1920, 1080))
    seen: list[list[str]] = []
    still = rs.take_still(URL, 10, speaker=speaker, fetch=_ok, run=_writes(frame, seen))
    assert f"scale={rs.STILL_WIDTH * 2}:-2" in seen[0]
    assert still.width / still.height == pytest.approx(4 / 5, abs=0.01)
    assert still.height == pytest.approx(1080 / speaker.zoom, abs=1)
    # Only the side of the room the speaker stands in.
    assert min(px[0] for px in Image.open(io.BytesIO(still.jpeg)).getdata()) > 100
    assert rs._speaker(None, None) is None and rs._speaker("no-such-plan", "for") is None


def test_each_answer_is_saved_as_it_comes_with_a_pause_between_files():
    saved, slept = [], []
    answers = iter([_writes(_frame()), _writes(None), _writes(_frame())])
    counts = rs.take_all(
        [(URL, 1), (URL, 2), (URL, 3)], lambda *row: saved.append(row), fetch=_ok,
        run=lambda cmd: next(answers)(cmd), sleep=slept.append,
    )  # fmt: skip
    assert counts == {"taken": 2, "none": 1, "stopped": 0}
    assert [(start, still is None) for _u, start, still in saved] == [(1, False), (2, True), (3, False)]
    assert slept == [rs.DEFAULT_DELAY_SECONDS] * 2


@pytest.mark.parametrize("probe", [Probe(403, "", b""), Probe(429, "", b""), Probe(200, "text/html", b"Just a moment...")])
def test_a_refusal_or_a_bot_check_ends_the_run_and_saves_nothing(probe):
    saved, asked = [], []
    counts = rs.take_all(
        [(URL, 1), (URL, 2)], lambda *row: saved.append(row), fetch=lambda u: asked.append(u) or probe,
        run=_writes(_frame()), sleep=lambda _s: None,
    )  # fmt: skip
    assert counts["stopped"] == 1 and len(asked) == 1 and saved == []
    with pytest.raises(StopFetch):
        rs.take_still(URL, 1, fetch=lambda _u: probe, run=_writes(_frame()))


def test_dbt_makes_the_same_empty_table():
    def columns(sql: str) -> list[str]:
        body = re.search(r"bronze\.bronze_reel_still \((.*?)\n\);", sql, re.S)[1]
        return [" ".join(line.split()).lower() for line in body.strip().splitlines()]

    macro = (ROOT / "dbt_project" / "macros" / "ensure_reel_still_table.sql").read_text()
    assert columns(rs.DDL) == columns(macro)
