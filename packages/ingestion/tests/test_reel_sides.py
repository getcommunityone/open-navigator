"""The two-sided Reel shows both sides, proves its quotes, and keeps text clear of the app's buttons (#6044)."""

from __future__ import annotations

import copy
import dataclasses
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
from ingestion.meetings import reel_words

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
        ({"outcome": ""}, "its outcome"),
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


def test_the_stamp_gives_the_outcome_and_its_day(raw):
    raw["decision"].update(date=date(2026, 5, 12), outcome="Rejected by voters")
    assert parse(raw).decision.stamp == "Rejected by voters  \u00b7  May 12, 2026"
    raw["decision"].update(date=None, outcome="No vote found")
    assert parse(raw).decision.stamp == "No vote found"


def test_the_outcome_is_on_every_clip_and_on_the_places_slide(raw):
    before = reel.draw_all(parse(raw))
    raw["decision"]["outcome"] = "Rental denied"
    after = reel.draw_all(parse(raw))
    changed = {name for name in before if before[name].tobytes() != after[name].tobytes()}  # fmt: skip
    assert changed == {"local", *(f"frame{i}" for i in range(len(raw["clips"])))}


def one_caption(raw, words, start=0.0, end=4.0, **more):
    raw["clips"][0].update(start=0.0, end=5.0, captions=[{"start": start, "end": end, "words": words, **more}])  # fmt: skip
    return parse(raw).clips[0]


def test_words_come_a_few_at_a_time_and_a_sentence_ends_its_line(raw):
    clip = one_caption(raw, "It goes to someone who can walk over. Two minutes.")
    lines = [" ".join(p.words) for p in reel.phrases(clip)]
    assert lines == ["It goes to someone", "who can walk over.", "Two minutes."]


def test_each_word_is_lit_at_the_second_it_is_said(raw, tmp_path):
    clip = one_caption(raw, "Petition pass now", start=1.0, end=3.0, at=[1.0, 1.6, 2.5])  # fmt: skip
    (phrase,) = reel.phrases(clip)
    assert phrase.at == (1.0, 1.6, 2.5)
    stills = {f"words0-0-{k}": tmp_path / f"{k}.png" for k in range(3)}
    track = reel.words_track(clip, 0, stills, tmp_path / "blank.png")
    shown = [row.split("/")[-1].strip("'") if row.startswith("file") else float(row.split()[1]) for row in track.splitlines()[1:]]  # fmt: skip
    assert shown == ["blank.png", 1.0, "0.png", 0.6, "1.png", 0.9, "2.png", 1.3, "blank.png", 2.2, "blank.png"]  # fmt: skip
    yellow = (253, 224, 71)
    plain = {c for _, c in reel.draw_words(phrase, 9).convert("RGB").getcolors(1 << 24)}
    lit = {c for _, c in reel.draw_words(phrase, 1).convert("RGB").getcolors(1 << 24)}
    assert yellow in lit and yellow not in plain


def test_words_without_times_share_the_captions_time_by_length(raw):
    clip = one_caption(raw, "a bbbbbb cc", start=1.0, end=4.0)
    assert reel.word_times(clip.captions[0]) == pytest.approx((1.0, 1.6, 3.2))


@pytest.mark.parametrize("at", [[1.0], [1.0, 2.0, 1.5], [0.5, 1.5, 2.0], [1.0, 2.0, 3.0]])
def test_word_times_that_dont_fit_the_caption_are_refused(raw, at):
    with pytest.raises(base.PlanError, match="Every word needs its own second"):
        one_caption(raw, "Petition pass now", start=1.0, end=3.0, at=at)


def test_every_saved_plan_has_its_word_times():
    for path in SAVED:
        plan = reel.parse_plan(yaml.safe_load(path.read_text(encoding="utf-8")), path.stem)  # fmt: skip
        assert all(line.at for clip in plan.clips for line in clip.captions), path.stem


def test_heard_words_time_the_written_ones_and_the_rest_share_the_gap():
    line = reel.Line(start=10.0, end=14.0, speaker="", words="we're gonna track you today")  # fmt: skip
    heard = [["we're", 0.0, 0.3], ["going", 0.5, 0.7], ["to", 0.7, 0.8], ["track", 1.5, 1.8], ["you", 2.0, 2.2], ["today.", 2.5, 3.0]]  # fmt: skip
    ((times, share),) = reel_words.align((line,), heard, 10.0)
    assert times == [10.0, 10.75, 11.5, 12.0, 12.5]
    assert share == pytest.approx(0.8)


def test_word_times_are_written_under_their_captions_and_nothing_else_changes(tmp_path):
    path = tmp_path / "plan.yaml"
    path.write_text("# a note\n  - start: 1\n    words: One two.\n    at: [1, 2]\nfoot: x\n")  # fmt: skip
    reel_words.write(path, [[1.0, 1.25]])
    assert path.read_text() == "# a note\n  - start: 1\n    words: One two.\n    at: [1, 1.25]\nfoot: x\n"  # fmt: skip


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
    monkeypatch.setattr(reel, "_refuse_short", lambda file, clip: None)
    clip = parse(raw).clips[0]
    assert reel.fetch_clip(clip, tmp_path) == reel.fetch_clip(clip, tmp_path)
    assert asked == [(f"{clip.source}?start={clip.start:g}&end={clip.end:g}", "open-navigator")]  # fmt: skip


@needs_ffmpeg
@pytest.mark.parametrize(("seconds", "whole"), [(4.0, True), (1.5, False)])
def test_a_download_that_stops_early_is_refused(raw, tmp_path, monkeypatch, seconds, whole):
    sent = tmp_path / "sent.mov"
    base._run(["ffmpeg", "-f", "lavfi", "-i", f"testsrc2=s=160x90:r=30:d={seconds}", "-f", "lavfi", "-i", f"sine=300:d={seconds}",
               "-preset", "ultrafast", str(sent)])  # fmt: skip
    monkeypatch.setattr(reel.urllib.request, "urlopen", lambda request, timeout: io.BytesIO(sent.read_bytes()))  # fmt: skip
    clip = one_caption(raw, "Petition pass now", end=3.0)
    clip = dataclasses.replace(clip, end=4.0)
    if whole:
        assert reel.fetch_clip(clip, tmp_path / "clips").exists()
        return
    with pytest.raises(RuntimeError, match="Only 1.5 of 4.0 seconds arrived"):
        reel.fetch_clip(clip, tmp_path / "clips")
    assert not [f for f in (tmp_path / "clips").iterdir() if ".part" not in f.name]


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


WINDSOR = yaml.safe_load((reel.PLANS / "windsor-plate-cameras.yaml").read_text(encoding="utf-8"))  # fmt: skip


@pytest.fixture
def paired():
    return copy.deepcopy(WINDSOR)


def test_full_statements_come_in_pairs(paired):
    assert set(parse(paired).full) == {"for", "against"}
    del paired["full"]["for"]
    with pytest.raises(base.PlanError, match="come in pairs"):
        parse(paired)


def test_each_sides_reel_ends_on_the_other_side(paired):
    plan = parse(paired)
    before = {side: reel.draw_next(plan, side).tobytes() for side in ("for", "against")}
    paired["local"]["for"]["quote"] = "a different quote"
    after = {side: reel.draw_next(parse(paired), side).tobytes() for side in ("for", "against")}  # fmt: skip
    assert before["against"] != after["against"]  # its card shows what the other side, for, said
    assert before["for"] == after["for"]


def test_a_full_statement_is_held_to_the_same_rules(paired):
    lines = paired["full"]["against"]["captions"]
    lines[0].update(words="I live at 4200 Sample Oak Drive")
    with pytest.raises(base.PlanError, match="address") as refused:
        parse(paired)
    assert "Sample Oak" not in str(refused.value)


def test_a_full_statement_has_its_own_limit(paired):
    clip = paired["full"]["against"]
    clip["end"] = clip["start"] + 121
    with pytest.raises(base.PlanError, match="the most is 120s"):
        parse(paired)


def test_side_is_refused_without_full_statements(raw, tmp_path):
    with pytest.raises(base.PlanError, match="no full statements"):
        reel.run("render", parse(raw), None, tmp_path / "out.mp4", side="for")


@needs_ffmpeg
def test_a_sides_reel_is_its_statement_and_the_other_sides_card(paired, tmp_path):
    recording = tmp_path / "clip.mp4"
    base._run(["ffmpeg", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=4", "-f", "lavfi", "-i", "sine=300:d=4", "-shortest",
               "-preset", "ultrafast", str(recording)])  # fmt: skip
    paired["full"]["for"].update(start=0.0, end=2.0, captions=[{"start": 0.1, "end": 1.5, "words": "Hello."}])  # fmt: skip
    out = reel.render(parse(paired), [recording], None, tmp_path / "for.mp4", preset="ultrafast", side="for")  # fmt: skip
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)], capture_output=True, check=True)  # fmt: skip
    assert float(probe.stdout) == pytest.approx(2.0 + reel.NEXT_SECONDS, abs=0.15)
