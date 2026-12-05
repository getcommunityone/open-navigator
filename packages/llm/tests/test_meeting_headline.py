"""Headline tier (#1832): trimming, output validation, the --max-usd cap and the dry run. No network, no database."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from llm.gemini import meeting_headline as mh

PROMPT = "version: 7\n\nWrite a headline.\n"
PRICES = {
    "models": {
        "gemini-2.5-flash-lite": {
            "source": "test",
            "read_date": "2026-11-14",
            "interactive": {"input_usd_per_1m": 0.10, "output_usd_per_1m": 0.40},
        }
    }
}


def _meeting(items: int = 12, filler: int = 60) -> list[dict]:
    """A timed meeting: an opening, then items alternating filler talk and a vote."""
    segs = [
        {
            "text": "Good evening the city council meeting is called to order",
            "start": 0.0,
        }
    ]
    t = 10.0
    for i in range(items):
        segs.append({"text": f"Next item is number {i + 1} on the agenda", "start": t})
        t += 5
        for j in range(filler):
            segs.append(
                {
                    "text": f"discussion of project {i} point {j} with details",
                    "start": t,
                }
            )
            t += 5
        if i % 2 == 0:
            segs.append(
                {"text": f"motion to approve item {i + 1} seconded", "start": t}
            )
            segs.append({"text": "all in favor aye the motion carries", "start": t + 5})
            t += 10
    return segs


def test_prompt_version_has_version_line_and_hash():
    v = mh.prompt_version(PROMPT)
    assert v.startswith("7-") and len(v) == len("7-") + 10
    assert mh.prompt_version(PROMPT + " ") != v


def test_real_prompt_is_short_and_versioned():
    text = mh.load_prompt()
    assert text.startswith("version:")
    assert mh.estimate_tokens(text) < 1500


def test_trim_whole_when_it_fits():
    segs = [
        {"text": "hello there", "start": 0.0},
        {"text": "motion carries", "start": 4.0},
    ]
    assert mh.trim_transcript("v", segs, 10_000) == "hello there motion carries"


def test_trim_keeps_opening_and_vote_episodes_within_budget():
    segs = _meeting()
    full = mh._full_text(segs)
    budget = len(full) // 4
    out = mh.trim_transcript("v", segs, budget)
    assert out.startswith("Good evening the city council")
    assert "all in favor aye the motion carries" in out
    assert len(out) <= budget + 50
    assert len(out) < len(full)


def test_trim_budget_respected_for_tiny_budget():
    out = mh.trim_transcript("v", _meeting(), 3_000)
    assert 0 < len(out) <= 3_100


def test_trim_untimed_falls_back_to_first_and_last():
    text = "OPENWORDS " + "filler " * 5000 + "CLOSEWORDS"
    out = mh.trim_transcript("v", [{"text": text, "start": 0.0}], 2_000)
    assert out.startswith("OPENWORDS") and out.endswith("CLOSEWORDS")
    assert len(out) <= 2_020


def test_trim_no_vote_episodes_falls_back_to_first_and_last():
    segs = [
        {
            "text": f"talk about parks number {i} OPEN"
            if i == 0
            else f"talk {i} END"
            if i == 399
            else f"talk {i}",
            "start": float(i),
        }
        for i in range(400)
    ]
    out = mh.trim_transcript("v", segs, 1_000)
    assert out.startswith("talk about parks")
    assert out.endswith("talk 399 END")
    assert len(out) <= 1_020


def test_validate_output_cleans_reply():
    obj = {
        "title": "one two three four five six seven eight nine ten eleven twelve thirteen fourteen",
        "summary": "  A short   summary. ",
        "decisions": [
            {"headline": f"Item {i}", "outcome": "Approved" if i == 0 else "weird"}
            for i in range(8)
        ]
        + [{"headline": "", "outcome": "approved"}, "junk"],
    }
    out = mh.validate_output(obj)
    assert out["title"].split()[-1] == "twelve"
    assert out["summary"] == "A short summary."
    assert len(out["decisions"]) == 5
    assert out["decisions"][0]["outcome"] == "approved"
    assert out["decisions"][1]["outcome"] == "unclear"


def test_validate_output_rejects_non_headline():
    assert mh.validate_output([]) is None
    assert mh.validate_output({"decisions": []}) is None
    assert mh.validate_output({"title": "T", "summary": "S"})["decisions"] == []


def test_parse_reply_invalid_json_is_none():
    assert mh.parse_reply("not json at all") is None
    assert (
        mh.parse_reply('{"title": "A", "summary": "B", "decisions": []}')["title"]
        == "A"
    )


def _patch_db(monkeypatch, segments_by_id, done=()):
    saved: list[dict] = []
    monkeypatch.setattr(mh, "load_segments", lambda conn, vid: segments_by_id.get(vid))
    monkeypatch.setattr(mh, "done_video_ids", lambda conn, version: set(done))
    monkeypatch.setattr(mh, "save_row", lambda conn, row: saved.append(row))
    return saved


GOOD = '{"title": "Council meeting", "summary": "They met.", "decisions": [{"headline": "Paving", "outcome": "approved"}]}'


def test_run_saves_and_skips_done(monkeypatch):
    saved = _patch_db(
        monkeypatch, {"a": _meeting(2, 5), "b": _meeting(2, 5), "c": None}, done=("b",)
    )
    calls: list[str] = []

    def caller(**kw):
        calls.append(kw["video_id"])
        return GOOD, 1000, 100

    stats = mh.run(
        MagicMock(),
        ["a", "b", "c"],
        caller=caller,
        prompt_text=PROMPT,
        prices=PRICES,
        max_usd=1.0,
    )
    assert calls == ["a"]
    assert (stats.done, stats.skipped_done, stats.skipped_no_transcript) == (1, 1, 1)
    assert saved[0]["video_id"] == "a" and saved[0][
        "prompt_version"
    ] == mh.prompt_version(PROMPT)
    assert saved[0]["decisions"][0]["outcome"] == "approved"
    assert stats.cost_usd == pytest.approx((1000 * 0.10 + 100 * 0.40) / 1e6)


def test_invalid_json_retries_once_then_records_failure(monkeypatch):
    saved = _patch_db(monkeypatch, {"a": _meeting(2, 5), "b": _meeting(2, 5)})
    n = {"a": 0}

    def caller(**kw):
        if kw["video_id"] == "a":
            n["a"] += 1
            return "garbage", 1000, 50
        return GOOD, 1000, 50

    stats = mh.run(
        MagicMock(),
        ["a", "b"],
        caller=caller,
        prompt_text=PROMPT,
        prices=PRICES,
        max_usd=1.0,
    )
    assert n["a"] == 2
    assert stats.failed == ["a"]
    assert [r["video_id"] for r in saved] == ["b"]


def test_cap_stops_the_loop(monkeypatch):
    saved = _patch_db(monkeypatch, {str(i): _meeting(2, 5) for i in range(10)})
    calls: list[str] = []

    def caller(**kw):
        calls.append(kw["video_id"])
        return GOOD, 300, 400  # $0.00019 per call

    stats = mh.run(
        MagicMock(),
        [str(i) for i in range(10)],
        caller=caller,
        prompt_text=PROMPT,
        prices=PRICES,
        max_usd=0.0006,
    )
    assert stats.stopped_by_cap
    assert 1 <= len(calls) < 10
    assert stats.cost_usd <= 0.0006
    assert len(saved) == len(calls)


def test_dry_run_makes_no_calls_and_no_writes(monkeypatch):
    saved = _patch_db(monkeypatch, {"a": _meeting(), "b": None})

    def boom(**kw):
        raise AssertionError("model called in a dry run")

    conn = MagicMock()
    stats = mh.run(
        conn, ["a", "b"], caller=boom, prompt_text=PROMPT, prices=PRICES, dry_run=True
    )
    assert saved == []
    conn.cursor.assert_not_called()  # no DDL either
    assert stats.done == 1 and stats.skipped_no_transcript == 1
    assert stats.output_tokens == mh.OUTPUT_ESTIMATE_TOKENS
    report = mh.dry_run_report(stats, "gemini-2.5-flash-lite", PRICES)
    assert "estimated price" in report and "$" in report


def test_main_requires_max_usd_without_dry_run(tmp_path):
    f = tmp_path / "ids.txt"
    f.write_text("a\n")
    assert mh.main(["--video-ids-file", str(f), "--database-url", "x"]) == 2


def test_load_video_ids_skips_comments_and_dupes(tmp_path):
    f = tmp_path / "ids.txt"
    f.write_text("# header\nabc  # note\n\nabc\ndef\n")
    assert mh.load_video_ids(f) == ["abc", "def"]
