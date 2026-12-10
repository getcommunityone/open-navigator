"""Offline tests for the Gemini audio pass helpers (#3042): offsets are added in code, turns snap to captions."""

from llm.gemini import audio_extract as ae
from llm.gemini.audio_extract import (
    Turn,
    absolute_lines,
    check_reply,
    estimate_cost,
    parse_clock,
    parse_turns,
    snap_to_captions,
)


def test_parse_clock_forms():
    assert parse_clock("04:39") == 279
    assert parse_clock("1:02:03") == 3723
    assert parse_clock("[12:05]") == 725
    assert parse_clock("04:39:691") == 279
    assert parse_clock("speaker") is None


def test_absolute_lines_adds_the_slice_offset_and_scopes_labels():
    text = "00:10 | S1 | official | Mayor Marks | Call to order.\nnot a turn\n29:59 | S2 | public | - | Thank you."
    out = absolute_lines(text, 1800, slice_no=2)
    assert out == [
        "1810 | s2:S1 | official | Mayor Marks | Call to order.",
        "3599 | s2:S2 | public | - | Thank you.",
    ]
    turns = parse_turns("\n".join(out))
    assert [t.t0_sec for t in turns] == [1810, 3599]
    assert turns[0].speaker == "s2:S1"


def test_snap_moves_matched_turns_to_the_caption_cue_and_scores():
    cues = [
        (279.6, "Everybody can take their seats. We're going to get started."),
        (288.2, "And then if you don't mind calling roll."),
        (
            4377.9,
            "Hi. My name is Tracy Etter, former software engineer starting nineteen seventy six",
        ),
    ]
    turns = [
        Turn(
            220,
            "s1:S1",
            "official",
            "-",
            "Everybody can take their seats, we're going to get started tonight",
        ),
        Turn(
            4318,
            "s3:S6",
            "public",
            "Etter",
            "Hi, my name is Tracy Etter, former software engineer starting nineteen",
        ),
        Turn(
            5000,
            "s3:S9",
            "public",
            "-",
            "Completely invented sentence about orbital rockets and moon gardens today",
        ),
    ]
    snapped, m = snap_to_captions(turns, cues)
    assert snapped[0].t0_sec == 279
    assert snapped[1].t0_sec == 4377
    assert snapped[2].t0_sec == 5000  # no match: keeps its time
    assert m["lines_checked"] == 3 and m["lines_matched"] == 2
    assert m["match_rate"] == round(2 / 3, 3)
    assert m["passed"] is False  # 67% matched is under the 70% invented-text bar


def test_reply_without_summary_fails():
    problems = check_reply({"turns": [{"t0_sec": 0, "t1_sec": 100}]}, 100)
    assert "summary is required (title and text)" in problems


def test_estimate_scales_with_length():
    assert estimate_cost(3600) > estimate_cost(1800) > 0


def test_find_text_skips_the_prompt_echo():
    from llm.gemini.audio_extract import _find_text

    raw = {
        "steps": [
            {"type": "user_input", "content": [{"type": "text", "text": "PROMPT"}]},
            {"type": "thought", "content": [{"type": "text", "text": "thinking"}]},
            {
                "type": "model_output",
                "content": [
                    {"type": "text", "text": "00:01 | S1 | official | - | Hi."}
                ],
            },
        ]
    }
    assert _find_text(raw) == "00:01 | S1 | official | - | Hi."


def test_video_times_after_the_first_slice_are_not_offset_twice():
    clip = "00:10 | S1 | official | - | Call to order.\n29:59 | S2 | public | - | Thank you."
    video = "34:41 | S1 | official | - | Let's go ahead.\n59:59 | S2 | staff | - | Yes."
    assert [ln.split(" | ")[0] for ln in absolute_lines(clip, 1800, slice_no=2)] == [
        "1810",
        "3599",
    ]
    assert [ln.split(" | ")[0] for ln in absolute_lines(video, 1800, slice_no=2)] == [
        "2081",
        "3599",
    ]
    # the first slice is the same either way
    assert absolute_lines(clip, 0, slice_no=1)[0].startswith("10 | s1:S1")


def test_a_refused_last_slice_past_the_end_counts_as_the_end():
    # Pilot 12-10: estimate 122 min, speech ran to 7142 s, the slice at 7200 s was refused.
    lines = ["5400 | s4:S1 | official | | Call to order.", "7142 | s4:S1 | official | | We're adjourned."]
    assert ae.last_turn_second(lines) == 7142
    assert ae.video_ended_before(7200, 7320, 7320, lines)
    # Not the last slice, or speech stopped long before it: a real failure, so it still raises.
    assert not ae.video_ended_before(5400, 7200, 7320, lines)
    assert not ae.video_ended_before(7200, 7320, 7320, ["3000 | s2:S1 | official | | Recess."])
    assert not ae.video_ended_before(0, 1800, 1800, [])


def test_spent_on_disk_counts_each_interaction_once_and_skips_rechecks(tmp_path, monkeypatch):
    import json as _json

    monkeypatch.setattr(ae, "_cache_dir", lambda vid: tmp_path / vid)
    d = tmp_path / "v1"
    d.mkdir()
    usage = {"total_input_tokens": 1_000_000, "total_output_tokens": 0}
    # The same paid slice saved twice (a rerun reused it), and a failed run's slice that a $0 row never counted.
    (d / "transcribe-A-00000-raw.json").write_text(_json.dumps({"id": "i1", "usage": usage}))
    (d / "transcribe-B-00000-raw.json").write_text(_json.dumps({"id": "i1", "usage": usage}))
    (d / "transcribe-A-01800-raw.json").write_text(_json.dumps({"id": "i2", "usage": usage}))
    (d / "pass2-v1-X-report.json").write_text(_json.dumps({"cost_usd": 0.5}))
    (d / "pass2-v1-Y-report.json").write_text(_json.dumps({"cost_usd": 0.5, "rechecked_from": "X"}))
    per_m = ae.PRICES["interactive"]["video_in"]
    assert ae.spent_on_disk(["v1"]) == round(2 * per_m + 0.5, 4)
