"""#3413: an OpenPublica transcript that spans too little of the meeting's listed length is not read from.

Pure tests: no warehouse, no model call. Segment rows are made up here for the arithmetic only.
"""

from __future__ import annotations

import argparse

from llm.gemini import audio_extract as ae
from llm.openpublica import turns as op


def segs(n: int, seconds_each: float = 60, words: int = 150, start: float = 0) -> list[dict]:
    """``n`` segments of ``words`` words, each ``seconds_each`` long: 150 words a minute by default."""
    return [
        {"start": start + i * seconds_each, "end": start + (i + 1) * seconds_each, "text": " ".join(["w"] * words), "speaker": 1}
        for i in range(n)
    ]


def test_coverage_is_the_span_over_the_listed_length() -> None:
    assert op.coverage(segs(30), 60) == 0.5
    assert op.coverage(segs(30, start=600), 60) == 0.5  # only the span's length counts
    assert op.coverage(segs(60), "60") == 1.0


def test_coverage_unknown_without_a_length_or_a_span() -> None:
    assert op.coverage(segs(30), None) is None
    assert op.coverage(segs(30), 0) is None
    assert op.coverage(segs(30), "n/a") is None
    assert op.coverage([], 60) is None


def test_short_and_full_on_both_sides_of_the_floor() -> None:
    # dense text (150 wpm, well over the words floor) that stops at 40 of 60 minutes
    got = op.thin_text(segs(40), 60.0, minutes=60, min_coverage=0.75)
    assert got == {
        "fallback_reason": "openpublica_text_short",
        "words_per_minute": 150.0,
        "min_words_per_minute": 60.0,
        "coverage": 0.667,
        "min_coverage": 0.75,
    }
    assert op.thin_text(segs(46), 60.0, minutes=60, min_coverage=0.75) is None  # 77%
    assert op.thin_text(segs(45), 60.0, minutes=60, min_coverage=0.75) is None  # exactly at the floor


def test_coverage_check_off_or_not_applicable() -> None:
    assert op.thin_text(segs(10), 60.0, minutes=60, min_coverage=0) is None
    assert op.thin_text(segs(10), 60.0, minutes=60, min_coverage=None) is None
    assert op.thin_text(segs(10), 60.0, minutes=None) is None  # no listed length: not checked
    # thin words win: the reason stays openpublica_text_thin and has no coverage
    got = op.thin_text(segs(10, words=10), 60.0, minutes=60)
    assert got["fallback_reason"] == "openpublica_text_thin" and "coverage" not in got
    # the default floor applies when none is passed
    assert op.thin_text(segs(10), 60.0, minutes=60)["min_coverage"] == op.MIN_COVERAGE


def test_run_writes_no_turn_file_for_short_text(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(
        op,
        "fetch_meeting_inputs",
        lambda ids, url=None: {"abc": {"segments": segs(20), "speaker_names": {}, "official_keys": set(), "flagged": set()}},
    )
    rows = op.run([{"video_id": "openpublica:abc", "minutes": 60}], tmp_path, use_model=False, min_wpm=60)
    assert rows[0]["status"] == "text_thin" and rows[0]["fallback_reason"] == "openpublica_text_short"
    assert rows[0]["coverage"] == 0.333
    assert not any(tmp_path.rglob("turns-openpublica-*"))


def test_run_skips_the_check_when_the_length_is_a_stand_in(tmp_path, monkeypatch) -> None:
    from llm.gemini import openpublica_audio as oa

    monkeypatch.setattr(
        op,
        "fetch_meeting_inputs",
        lambda ids, url=None: {"abc": {"segments": segs(20), "speaker_names": {}, "official_keys": set(), "flagged": set()}},
    )
    entry = oa.meeting_entry({"meeting_id": "abc", "video_url": "https://example.org/v.mp4", "source_url": None,
                              "place": "Testville", "state_code": "ZZ", "meeting_date": "2026-01-01",
                              "duration_seconds": None})
    assert entry["minutes"] == 60 and entry["minutes_known"] is False
    # 20 minutes of text against a stand-in 60 is not "short": the coverage check is skipped
    assert op.thin_text(segs(20), 60.0, minutes=None) is None
    monkeypatch.setattr(op, "build_meeting", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("reached the read")))
    try:
        op.run([entry], tmp_path, use_model=False, min_wpm=60)
    except RuntimeError as exc:
        assert "reached the read" in str(exc)  # past the thin check: not held back


def test_batch_item_passes_the_floor_and_keeps_coverage(monkeypatch, tmp_path) -> None:
    seen: dict = {}

    def fake_run(meetings, out_dir, *, budget_usd=None, min_wpm=None, min_coverage=None, **_):
        seen["min_coverage"] = min_coverage
        return [{"video_id": meetings[0]["video_id"], "status": "text_thin", "cost_usd": 0.0,
                 "fallback_reason": "openpublica_text_short", "words_per_minute": 150.0,
                 "min_words_per_minute": min_wpm, "coverage": 0.5, "min_coverage": min_coverage}]

    monkeypatch.setattr(op, "run", fake_run)
    monkeypatch.setattr(ae, "spent_on_disk", lambda ids: 0.0)
    monkeypatch.setattr(ae, "_audio_root", lambda: tmp_path)
    m = {"video_id": "openpublica:abc", "place": "Testville", "state": "ZZ", "date": "2026-01-01", "minutes": 60}
    ns = argparse.Namespace(cap_usd=1.0, min_openpublica_wpm=None, min_openpublica_coverage=None)
    got = ae._openpublica_item(m, ns, ["openpublica:abc"])
    assert seen["min_coverage"] == op.MIN_COVERAGE
    assert got["fallback_reason"] == "openpublica_text_short" and got["coverage"] == 0.5
    ns.min_openpublica_coverage = 0.9
    ae._openpublica_item(m, ns, ["openpublica:abc"])
    assert seen["min_coverage"] == 0.9
