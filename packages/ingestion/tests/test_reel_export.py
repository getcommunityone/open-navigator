"""The Reel exporter refuses mixed-up, loaded or badly timed plans, and keeps text clear of the app's buttons."""

from __future__ import annotations

import copy
import json
import shutil
import subprocess

import pytest
import yaml
from ingestion.meetings import reel_export as reel

needs_fonts = pytest.mark.skipif(
    not reel.FONTS.is_dir(), reason="needs the DejaVu fonts"
)
needs_ffmpeg = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="needs ffmpeg"
)
RAW = yaml.safe_load((reel.PLANS / "u9ip5bJeEaQ.yaml").read_text(encoding="utf-8"))


@pytest.fixture
def raw():
    return copy.deepcopy(RAW)


@needs_fonts
@pytest.mark.parametrize("path", sorted(reel.PLANS.glob("*.yaml")), ids=lambda p: p.stem)  # fmt: skip
def test_every_saved_plan_is_valid_and_fits_the_safe_area(path):
    plan = reel.load_plan(path)
    images = [reel.draw_opening(plan), reel.draw_closing(plan), reel.draw_clip_frame(plan)]  # fmt: skip
    for image in images + [reel.draw_caption(c) for c in plan.captions]:
        corner = image.getpixel((0, 0))
        for box in (
            (reel.SAFE_RIGHT + 1, 0, reel.WIDTH, reel.HEIGHT),
            (0, reel.SAFE_BOTTOM + 1, reel.WIDTH, reel.HEIGHT),
        ):
            assert image.crop(box).getcolors() == [
                ((box[2] - box[0]) * (box[3] - box[1]), corner)
            ]


def test_a_preview_cannot_show_a_vote(raw):
    raw["kind"] = "preview"
    with pytest.raises(reel.PlanError, match="hasn't happened"):
        reel.parse_plan(raw)


def test_a_recap_needs_its_result(raw):
    del raw["closing"]["result"]
    with pytest.raises(reel.PlanError, match="outcome"):
        reel.parse_plan(raw)


@pytest.mark.parametrize("words", ["A red flag", "They voted while you were at work"])
def test_loaded_or_assumed_wording_is_refused(raw, words):
    raw["opening"]["headline"] = words
    with pytest.raises(reel.PlanError, match="Loaded"):
        reel.parse_plan(raw)


def test_length_and_caption_times_are_checked(raw):
    long = copy.deepcopy(raw)
    long["opening"]["seconds"] = 4
    with pytest.raises(reel.PlanError, match="opening card is 4s; the most is 3s"):
        reel.parse_plan(long)
    raw["clip"]["captions"][-1]["end"] = 1060
    with pytest.raises(reel.PlanError, match="outside the clip"):
        reel.parse_plan(raw)


@needs_fonts
def test_copy_that_reaches_the_bottom_fifth_is_refused(raw):
    raw["opening"]["headline"] = "contract " * 60
    with pytest.raises(reel.PlanError, match="bottom fifth"):
        reel.draw_opening(reel.parse_plan(raw))


def test_music_is_chosen_not_assumed():
    assert reel.main(["render", "u9ip5bJeEaQ"]) == 1


def test_music_expression_ducks_under_the_clip():
    expression = reel.music_volume(9, 23.6)

    def at(t):
        clip = lambda x, low, high: max(low, min(high, x))
        return eval(expression, {"clip": clip, "t": t})

    assert at(0) == at(8.5) == pytest.approx(reel.MUSIC_ON_CARDS)
    assert at(9) == at(23.6) == pytest.approx(reel.MUSIC_UNDER_VOICE)
    assert at(24.1) == at(32) == pytest.approx(reel.MUSIC_ON_CARDS)


@needs_fonts
@needs_ffmpeg
def test_render_writes_a_vertical_30_fps_file_with_music(raw, tmp_path):
    recording, music = tmp_path / "meeting.mp4", tmp_path / "bed.wav"
    reel._run(
        ["ffmpeg", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=15", "-f", "lavfi", "-i",
         "sine=300:d=15", "-shortest", "-preset", "ultrafast", str(recording)]
    )  # fmt: skip
    reel._run(["ffmpeg", "-f", "lavfi", "-i", "sine=600:d=4", str(music)])
    shift = raw["clip"]["start"]
    raw["clip"]["start"] = 0
    raw["clip"]["end"] -= shift
    for caption in raw["clip"]["captions"]:
        caption["start"] = max(0, caption["start"] - shift)
        caption["end"] = min(raw["clip"]["end"], caption["end"] - shift)
    plan = reel.parse_plan(raw)
    output = reel.render(
        plan, recording, music, tmp_path / "reel.mp4", preset="ultrafast"
    )
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(output)],
        capture_output=True, check=True,
    )  # fmt: skip
    found = json.loads(probe.stdout)
    video = next(s for s in found["streams"] if s["codec_type"] == "video")
    assert (video["width"], video["height"], video["r_frame_rate"]) == (1080, 1920, "30/1")  # fmt: skip
    assert any(s["codec_type"] == "audio" for s in found["streams"])
    assert float(found["format"]["duration"]) == pytest.approx(plan.seconds, abs=0.1)
