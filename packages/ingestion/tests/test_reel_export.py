"""The Reel exporter refuses mixed-up, loaded or badly timed plans, and keeps text clear of the app's buttons."""

from __future__ import annotations

import copy
import json
import re
import shutil
import subprocess
from contextlib import contextmanager
from datetime import date

import pytest
import yaml
from ingestion.meetings import reel_export as reel
from scrapers.youtube.continuous import LockHeldError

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


@pytest.mark.parametrize(
    "words",
    [
        "A red flag",
        "They voted while you were at work",
        "Residents hate this contract",
        "Residents love the plan",
        "Town fights the contract",
        "Furious residents spoke",
        "Backlash over cameras",
        "Residents are saying no",
        "The contract is being stopped",
        "Oppose this contract",
        "Tell council what you think",
        "The meeting is Tuesday. Support the plan",
        "Vote yes on Tuesday",
        "Vote no on Tuesday",
    ],
)
def test_loaded_or_assumed_wording_is_refused(raw, words):
    raw["opening"]["headline"] = words
    with pytest.raises(reel.PlanError, match="Loaded"):
        reel.parse_plan(raw)


def test_the_place_the_meeting_and_the_speaker_labels_are_checked_too(raw):
    for change in (
        lambda plan: plan.update(place="Furious, Alabama"),
        lambda plan: plan.update(meeting="Secret scandal"),
        lambda plan: plan["clip"]["captions"][0].update(speaker="Furious resident"),
    ):
        plan = copy.deepcopy(raw)
        change(plan)
        with pytest.raises(reel.PlanError, match="Loaded"):
            reel.parse_plan(plan)


@pytest.mark.parametrize(
    "words",
    [
        "City Secretary",
        "Islamic Center rezoning",
        "Love County, Oklahoma",
        "Fire fighting equipment",
        "$2 million to support housing",
        "Residents who spoke opposed the cameras",
    ],
)
def test_neutral_words_that_look_like_loaded_ones_are_kept(raw, words):
    raw["opening"]["headline"] = words
    reel.parse_plan(raw)


@pytest.mark.parametrize(
    "words", ["Approved 6-0", "6 yes · 0 no", "5-1", "Council passes the contract"]
)
def test_a_preview_cannot_state_an_outcome_in_any_line(raw, words):
    raw["kind"] = "preview"
    del raw["closing"]["result"]
    raw["opening"]["headline"] = "Council votes January 5 on an Axon contract"
    raw["closing"]["lines"] = ["If the council approves it, the term is 8 years"]
    reel.parse_plan(raw)
    for lines in (
        raw["closing"]["lines"],
        raw["opening"]["lines"],
        raw["clip"]["receipt"],
    ):
        lines.append(words)
        with pytest.raises(reel.PlanError, match="hasn't happened"):
            reel.parse_plan(raw)
        lines.pop()


@pytest.mark.parametrize(
    ("place", "meeting"),
    [
        ("Example City Schools", "City Council"),
        ("Example, Alabama", "Board of Education"),
        ("Example ISD", "Regular meeting"),
    ],
)
def test_school_meetings_are_refused(raw, place, meeting):
    raw.update(place=place, meeting=meeting)
    with pytest.raises(reel.PlanError, match="School meetings"):
        reel.parse_plan(raw)


@pytest.mark.parametrize(
    ("words", "what"),
    [
        ("We are here to honor these students", "child or young person"),
        ("A 9-year-old was there", "age under 18"),
        ("That is bullshit", "unsafe"),
        ("I live at 123 Example Street", "home address"),
        ("I  live\nat 123 Example Street", "home address"),
        ("Pat Doe, 45 Oak Circle", "name and a street address"),
        ("Good evening, 123 Example Street", "street address"),
        ("I\u2019ve been diagnosed with cancer", "own health"),
        ("I am homeless", "own health"),
    ],
)
def test_a_caption_the_reels_page_would_leave_out_is_refused(raw, words, what):
    raw["clip"]["captions"][0].update(speaker="Resident", words=words)
    with pytest.raises(reel.PlanError, match=what) as refused:
        reel.parse_plan(raw)
    assert words not in str(refused.value)


def test_an_address_split_over_two_captions_is_refused(raw):
    raw["clip"]["captions"][1]["words"] = "Good evening. I live"
    raw["clip"]["captions"][2]["words"] = "at 123 Example Street."
    with pytest.raises(reel.PlanError, match="home address"):
        reel.parse_plan(raw)


def test_our_own_lines_follow_the_same_rules(raw):
    raw["clip"]["receipt"].append("Award for a 9-year-old")
    with pytest.raises(reel.PlanError, match="age under 18"):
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


@needs_fonts
@pytest.mark.parametrize("action", [["check"], ["fetch"], ["render", "--no-music"]])
def test_copy_that_does_not_fit_is_refused_before_any_download(
    raw, tmp_path, monkeypatch, action
):
    monkeypatch.setattr(reel, "fetch", lambda plan: pytest.fail("downloaded"))
    raw["opening"]["headline"] = "contract " * 60
    path = tmp_path / "plan.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    assert reel.main([action[0], str(path), *action[1:]]) == 1


@needs_fonts
def test_check_passes_the_saved_plan(capsys):
    assert reel.main(["check", "u9ip5bJeEaQ"]) == 0
    assert reel.NEUTRAL_LINE in capsys.readouterr().out


def test_the_neutral_line_is_the_sites_word_for_word():
    source = (reel.REPO / "web_app/src/utils/neutralLine.ts").read_text("utf-8")
    assert re.search(r"NEUTRAL_LINE =\s*'([^']+)'", source)[1] == reel.NEUTRAL_LINE


@needs_fonts
def test_every_closing_card_draws_the_neutral_line_in_the_safe_area(raw, monkeypatch):
    drawn = []
    text = reel.Card.text

    def spy(self, y, words, size, *args, **kwargs):
        below = text(self, y, words, size, *args, **kwargs)
        drawn.append((words, size, y, below))
        return below

    monkeypatch.setattr(reel.Card, "text", spy)
    raw["closing"] = {"seconds": 4, "result": "6 yes"}
    reel.draw_closing(reel.parse_plan(raw))
    words, size, top, below = drawn[-1]
    assert words == reel.NEUTRAL_LINE
    assert size >= 36
    assert reel.TOP < top < below <= reel.SAFE_BOTTOM


@needs_fonts
def test_closing_copy_never_covers_the_neutral_line(raw):
    raw["closing"]["lines"] = ["Source: city agenda"] * 10
    with pytest.raises(reel.PlanError, match="neutral line"):
        reel.draw_closing(reel.parse_plan(raw))


def test_the_next_meeting_is_left_off_after_its_date(raw):
    plan = reel.parse_plan(raw)
    assert "Jan 5" in reel.closing_lines(plan, date(2027, 1, 5))[0]
    assert reel.closing_lines(plan, date(2027, 1, 6)) == raw["closing"]["lines"]
    raw["closing"]["lines"].append("Next meeting: Tue, Jan 5")
    with pytest.raises(reel.PlanError, match="closing.next_meeting"):
        reel.parse_plan(raw)


@pytest.fixture
def youtube(monkeypatch, tmp_path):
    """The order of a download's steps, with no request made."""
    steps = []

    @contextmanager
    def lock(**_):
        steps.append("lock")
        yield
        steps.append("unlock")

    monkeypatch.setattr(reel, "OUTPUT", tmp_path)
    monkeypatch.setattr(reel, "youtube_lock", lock)
    monkeypatch.setattr(reel, "require_vpn", lambda: steps.append("guard"))
    monkeypatch.setattr(reel, "note_youtube_refusal", lambda why: steps.append("rest"))
    monkeypatch.setattr(reel, "_run", lambda command: steps.append("yt-dlp"))
    return steps


def test_a_download_takes_its_turn_and_checks_the_vpn_first(raw, youtube):
    reel.fetch(reel.parse_plan(raw))
    assert youtube == ["lock", "guard", "yt-dlp", "unlock"]


def test_a_refused_piece_ends_the_download_instead_of_being_asked_for_again(raw, youtube, monkeypatch):
    commands = []
    monkeypatch.setattr(reel, "_run", commands.append)
    reel.fetch(reel.parse_plan(raw))
    command = commands[0]
    for option in ("--retries", "--extractor-retries", "--fragment-retries"):
        assert command[command.index(option) + 1] == "0"
    assert "--abort-on-unavailable-fragments" in command


@needs_fonts
def test_no_request_is_made_when_the_vpn_guard_says_no(youtube, monkeypatch):
    def off():
        raise reel.VpnRequiredError("Surfshark is off")

    monkeypatch.setattr(reel, "require_vpn", off)
    with pytest.raises(SystemExit) as stopped:
        reel.main(["render", "u9ip5bJeEaQ", "--no-music"])
    assert stopped.value.code == 5
    assert "yt-dlp" not in youtube


@needs_fonts
def test_no_request_is_made_while_another_download_has_the_lock(youtube, monkeypatch):
    def held(**_):
        raise LockHeldError("YouTube lock is already held")

    monkeypatch.setattr(reel, "youtube_lock", held)
    assert reel.main(["fetch", "u9ip5bJeEaQ"]) == 1
    assert youtube == []


@pytest.mark.parametrize(
    ("answer", "rested"),
    [
        ("HTTP Error 403: Forbidden", True),
        ("HTTP Error 429: Too Many Requests", True),
        ("Sign in to confirm you're not a bot", True),
        ("Requested format is not available", False),
    ],
)
def test_a_refusal_is_recorded_once_and_not_retried(
    raw, youtube, monkeypatch, answer, rested
):
    def refuse(command):
        youtube.append("yt-dlp")
        raise RuntimeError(f"yt-dlp failed:\nERROR: {answer}")

    monkeypatch.setattr(reel, "_run", refuse)
    with pytest.raises(RuntimeError, match="YouTube refused" if rested else "format"):
        reel.fetch(reel.parse_plan(raw))
    assert youtube == ["lock", "guard", "yt-dlp"] + ["rest"] * rested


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
