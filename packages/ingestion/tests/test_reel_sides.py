"""The two-sided Reel shows both sides, proves its quotes, and keeps text clear of the app's buttons (#6044)."""

from __future__ import annotations

import copy
import io
import json
import shutil
import subprocess
import urllib.error
from datetime import date

import pytest
import yaml
from ingestion.meetings import reel_export as base
from ingestion.meetings import reel_sides as reel

needs_ffmpeg = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="needs ffmpeg"
)
SAVED = sorted(reel.PLANS.glob("*.yaml"))
RAW = yaml.safe_load((reel.PLANS / "tuscaloosa-short-term-rentals.yaml").read_text(encoding="utf-8"))  # fmt: skip


@pytest.fixture
def raw():
    return copy.deepcopy(RAW)


def parse(raw):
    return reel.parse_plan(raw, "sample")


@pytest.mark.parametrize("path", SAVED, ids=lambda p: p.stem)
def test_every_saved_plan_is_valid_and_clear_of_the_apps_buttons(path):
    plan = reel.parse_plan(yaml.safe_load(path.read_text(encoding="utf-8")), path.stem)
    stills = reel.draw_all(plan)
    for name in ("local", "national", "closing"):
        for box in (
            (base.SAFE_RIGHT + 2, 0, base.WIDTH, base.HEIGHT),
            (0, base.SAFE_BOTTOM + 1, base.WIDTH, base.HEIGHT),
        ):
            assert stills[name].crop(box).tobytes() == reel._background().crop(box).tobytes()  # fmt: skip


@pytest.mark.parametrize("part", ["local", "national"])
@pytest.mark.parametrize("side", ["for", "against"])
def test_a_slide_with_one_side_is_refused(raw, part, side):
    del raw[part][side]
    with pytest.raises(base.PlanError, match="only one side"):
        parse(raw)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"date": "May 2026"}, "decision.date"),
        ({"result": ""}, "its result"),
        ({"source": "the clerk said so"}, "public record"),
    ],
)
def test_a_decision_needs_its_date_result_and_record(raw, change, message):
    raw["decision"].update(change)
    with pytest.raises(base.PlanError, match=message):
        parse(raw)


def test_a_plan_without_a_decision_is_refused(raw):
    del raw["decision"]
    with pytest.raises(base.PlanError, match="decision"):
        parse(raw)


def test_the_stamp_gives_the_day_or_says_no_vote_was_found(raw):
    raw["decision"]["date"] = date(2026, 5, 12)
    assert parse(raw).decision.stamp == "Decided May 12, 2026"
    raw["decision"]["date"] = None
    assert parse(raw).decision.stamp == "No vote found"


def test_the_places_slide_and_every_clip_change_with_the_decision_date(raw):
    before = reel.draw_all(parse(raw))
    raw["decision"]["date"] = date(2025, 1, 2)
    after = reel.draw_all(parse(raw))
    changed = {name for name in before if before[name].tobytes() != after[name].tobytes()}  # fmt: skip
    assert changed == {"local", *(f"frame{i}" for i in range(len(raw["clips"])))}


def test_the_second_voice_is_from_the_other_side(raw):
    raw["clips"][1], raw["clips"][2] = raw["clips"][2], raw["clips"][1]
    with pytest.raises(base.PlanError, match="opposite sides"):
        parse(raw)
    raw["clips"] = raw["clips"][:1]
    with pytest.raises(base.PlanError, match="opposite sides"):
        parse(raw)


def test_a_clip_from_another_meeting_shows_its_own_day(raw):
    before = reel.draw_all(parse(raw))
    raw["clips"][0]["day"] = date(2026, 1, 5)
    after = reel.draw_all(parse(raw))
    assert before["frame0"].tobytes() != after["frame0"].tobytes()
    assert before["frame1"].tobytes() == after["frame1"].tobytes()


@pytest.mark.parametrize("field", ["quote", "who", "source", "second"])
def test_a_quote_needs_its_proof(raw, field):
    raw["national"]["for"][field] = None
    with pytest.raises(base.PlanError, match="A quote needs"):
        parse(raw)


def test_a_source_is_a_recording(raw):
    raw["national"]["for"]["source"] = "http://example.com/page"
    with pytest.raises(base.PlanError, match="A source is"):
        parse(raw)


def test_the_wording_rules_cover_hook_reasons_and_labels(raw):
    for change in (
        lambda r: r["hook"].append("Residents slam the plan"),
        lambda r: r["local"]["for"].update(reason="Backlash grows"),
        lambda r: r["closing"].update(question="Tell the council what you think"),
    ):
        plan = copy.deepcopy(raw)
        change(plan)
        with pytest.raises(base.PlanError, match="Loaded"):
            parse(plan)


def test_an_address_in_a_caption_is_refused_and_not_repeated(raw):
    raw["clips"][1]["captions"][0]["words"] = "I live at 4200 Sample Oak Drive"
    with pytest.raises(base.PlanError, match="address") as error:
        parse(raw)
    assert "4200" not in str(error.value)


def test_strong_language_in_a_quote_is_refused(raw):
    raw["national"]["against"]["quote"] = "this is bullshit"
    with pytest.raises(base.PlanError, match="unsafe or strong language"):
        parse(raw)


def test_school_meetings_are_refused(raw):
    raw["clips"][-1]["who"] = "School board"
    with pytest.raises(base.PlanError, match="School"):
        parse(raw)


def test_a_reel_is_a_minute_at_most(raw):
    raw["clips"][0]["end"] = raw["clips"][0]["start"] + 40
    with pytest.raises(base.PlanError, match="the most is 60s"):
        parse(raw)


def test_copy_that_would_sit_under_the_buttons_is_refused(raw):
    raw["national"]["for"]["reason"] = "A reason that goes on and on and can't fit on its one line"  # fmt: skip
    with pytest.raises(base.PlanError, match="shorten"):
        reel.draw_all(parse(raw))


def test_a_quote_is_looked_up_near_its_second(raw, tmp_path):
    plan = parse(raw)
    said = plan.national.against
    assert reel.quote_found(said, tmp_path) is None
    folder = tmp_path / said.source
    folder.mkdir()
    line = "{} | s6:S13 | public | - | It opposes this because it, um, misdiagnoses the problem and will not deliver housing relief here."
    words = folder / "transcribe-20261214T000000Z-abc.txt"
    words.write_text(line.format(int(said.second)), encoding="utf-8")
    assert reel.quote_found(said, tmp_path) is True
    words.write_text(line.format(int(said.second) + 900), encoding="utf-8")
    assert reel.quote_found(said, tmp_path) is False
    with pytest.raises(base.PlanError, match="aren't in our transcript"):
        reel.refuse_missing_quotes(plan, tmp_path)


def test_archive_org_cuts_the_clip_and_it_is_asked_for_once(raw, tmp_path, monkeypatch):
    asked = []

    def answer(request, timeout):
        asked.append((request.full_url, request.get_header("User-agent")))
        return io.BytesIO(b"video")

    monkeypatch.setattr(reel.urllib.request, "urlopen", answer)
    clip = parse(raw).clips[0]
    assert reel.fetch_clip(clip, tmp_path) == reel.fetch_clip(clip, tmp_path)
    assert asked == [(f"{clip.source}?start={clip.start:g}&end={clip.end:g}", "open-navigator")]  # fmt: skip


@pytest.mark.parametrize("code", [401, 403, 429])
def test_a_refusal_stops_and_leaves_no_file(raw, tmp_path, monkeypatch, code):
    asked = []

    def refuse(request, timeout):
        asked.append(request)
        raise urllib.error.HTTPError(request.full_url, code, "no", {}, None)

    monkeypatch.setattr(reel.urllib.request, "urlopen", refuse)
    with pytest.raises(urllib.error.HTTPError):
        reel.fetch_clip(parse(raw).clips[0], tmp_path)
    assert len(asked) == 1
    assert not list(tmp_path.glob("*.mp4"))


def test_the_command_line_runs_a_two_sided_plan(capsys, monkeypatch, tmp_path):
    monkeypatch.setattr(reel, "TRANSCRIPTS", tmp_path)
    assert base.main(["check", "tuscaloosa-short-term-rentals"]) == 0
    assert "Across the country" in capsys.readouterr().out
    assert base.main(["render", "tuscaloosa-short-term-rentals"]) == 1


def test_the_date_reads_the_way_the_slides_write_it():
    assert reel._day(date(2026, 9, 28)) == "Sept 28, 2026"


@needs_ffmpeg
def test_render_plays_music_under_the_slides_and_not_the_clip(raw, tmp_path):
    recording, music = tmp_path / "clip.mp4", tmp_path / "bed.wav"
    base._run(["ffmpeg", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=4", "-f", "lavfi", "-i", "sine=300:d=4", "-shortest",
               "-preset", "ultrafast", str(recording)])  # fmt: skip
    base._run(["ffmpeg", "-f", "lavfi", "-i", "sine=900:d=6", str(music)])
    raw["clips"] = [{**c, "start": 0.0, "end": 2.0, "captions": [{"start": 0.1, "end": 1.5, "words": "Hello."}]} for c in raw["clips"][:2]]  # fmt: skip
    plan = parse(raw)
    out = reel.render(plan, [recording, recording], music, tmp_path / "reel.mp4", preset="ultrafast")  # fmt: skip
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(out)],
        capture_output=True, check=True,
    )  # fmt: skip
    found = json.loads(probe.stdout)
    video = next(s for s in found["streams"] if s["codec_type"] == "video")
    assert (video["width"], video["height"], video["pix_fmt"]) == (1080, 1920, "yuv420p")  # fmt: skip
    assert float(found["format"]["duration"]) == pytest.approx(plan.seconds, abs=0.15)

    def level(start, seconds):
        log = base._run(["ffmpeg", "-hide_banner", "-ss", str(start), "-t", str(seconds), "-i", str(out), "-vn", "-af",
                         "bandpass=f=900:w=60,volumedetect", "-f", "null", "-"])  # fmt: skip
        return float(log.split("mean_volume:")[1].split()[0])

    assert level(8, 4) > level(0.5, 1.5) + 10
