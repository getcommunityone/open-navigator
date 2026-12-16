"""#3413: an OpenPublica transcript thinner than the meeting is not read from; the batch falls back to Gemini.

Pure tests: no warehouse, no model call. Segment rows are made up here for the arithmetic only.
"""

from __future__ import annotations

import argparse

from llm.gemini import audio_extract as ae
from llm.openpublica import turns as op


def segs(words_per_segment: int, n: int, seconds_each: float, speaker: int | None = 1) -> list[dict]:
    return [
        {"id": i, "start": i * seconds_each, "end": (i + 1) * seconds_each, "text": " ".join(["word"] * words_per_segment), "speaker": speaker}
        for i in range(n)
    ]


def test_words_per_minute_is_words_over_the_span() -> None:
    # 10 segments of 20 words over 10 minutes: 200 words / 10 min = 20 wpm
    assert op.words_per_minute(segs(20, 10, 60)) == 20
    # unlabelled segments count too: the question is how much text there is
    assert op.words_per_minute(segs(20, 10, 60, speaker=None)) == 20


def test_words_per_minute_unmeasurable() -> None:
    assert op.words_per_minute([]) is None
    assert op.words_per_minute(None) is None
    assert op.words_per_minute([{"start": 5, "end": 5, "text": "one"}]) is None
    assert op.words_per_minute([{"start": 0, "end": 60, "text": "  "}]) is None


def test_thin_and_full_on_both_sides_of_the_floor() -> None:
    floor = 100.0
    full = segs(101, 5, 60)  # 101 wpm
    thin = segs(99, 5, 60)  # 99 wpm
    assert op.thin_text(full, floor) is None
    got = op.thin_text(thin, floor)
    assert got == {"fallback_reason": "openpublica_text_thin", "words_per_minute": 99.0, "min_words_per_minute": floor}
    # exactly at the floor is full enough
    assert op.thin_text(segs(100, 5, 60), floor) is None


def test_check_off_and_unmeasurable_text() -> None:
    assert op.thin_text(segs(1, 5, 60), 0) is None
    assert op.thin_text(segs(1, 5, 60), None) is None
    assert op.thin_text([], 50)["words_per_minute"] is None


def test_run_writes_no_turn_file_for_thin_text(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(
        op,
        "fetch_meeting_inputs",
        lambda ids, url=None: {"abc": {"segments": segs(10, 6, 60), "speaker_names": {}, "official_keys": set(), "flagged": set()}},
    )
    rows = op.run([{"video_id": "openpublica:abc"}], tmp_path, use_model=False, min_wpm=50)
    assert rows == [
        {
            "video_id": "openpublica:abc",
            "status": "text_thin",
            "cost_usd": 0.0,
            "fallback_reason": "openpublica_text_thin",
            "words_per_minute": 10.0,
            "min_words_per_minute": 50,
        }
    ]
    assert not any(tmp_path.rglob("turns-openpublica-*"))


def test_batch_item_hands_thin_text_back_with_its_reason(monkeypatch, tmp_path) -> None:
    seen: dict = {}

    def fake_run(meetings, out_dir, *, budget_usd=None, min_wpm=None, **_):
        seen["min_wpm"] = min_wpm
        return [{"video_id": meetings[0]["video_id"], "status": "text_thin", "cost_usd": 0.0,
                 "fallback_reason": "openpublica_text_thin", "words_per_minute": 41.5, "min_words_per_minute": min_wpm}]

    monkeypatch.setattr(op, "run", fake_run)
    monkeypatch.setattr(ae, "spent_on_disk", lambda ids: 0.0)
    monkeypatch.setattr(ae, "_audio_root", lambda: tmp_path)
    m = {"video_id": "openpublica:abc", "place": "Testville", "state": "ZZ", "date": "2026-01-01"}
    got = ae._openpublica_item(m, argparse.Namespace(cap_usd=1.0, min_openpublica_wpm=None), ["openpublica:abc"])
    assert seen["min_wpm"] == op.MIN_WORDS_PER_MINUTE  # the flag's default falls back to the module floor
    assert got == {"status": "text_thin", "fallback_reason": "openpublica_text_thin", "words_per_minute": 41.5,
                   "min_words_per_minute": op.MIN_WORDS_PER_MINUTE}
    ae._openpublica_item(m, argparse.Namespace(cap_usd=1.0, min_openpublica_wpm=80.0), ["openpublica:abc"])
    assert seen["min_wpm"] == 80.0


def _batch(monkeypatch, tmp_path, allow_gemini: bool) -> list[dict]:
    """Drive run_batch with a thin OpenPublica meeting; no network, no model, no warehouse."""
    import json

    from llm.gemini import openpublica_audio

    m = {"video_id": "openpublica:abc", "place": "Testville", "state": "ZZ", "date": "2026-01-01"}  # no minutes
    meetings = tmp_path / "m.json"
    meetings.write_text(json.dumps([m]))
    out = tmp_path / "progress.json"
    monkeypatch.setattr(openpublica_audio, "read_youtube_meetings", lambda root: {})
    monkeypatch.setattr(openpublica_audio, "order_by_duplicate_guard", lambda ms, yt: (ms, [], []))
    monkeypatch.setattr(ae, "_audio_root", lambda: tmp_path)
    monkeypatch.setattr(ae, "spent_on_disk", lambda ids: 0.0)
    monkeypatch.setattr(ae, "_api_keys", lambda: [("GEMINI_TEST_KEY", "x")])
    thin = {"status": "text_thin", "fallback_reason": "openpublica_text_thin", "words_per_minute": 12.0, "min_words_per_minute": 60.0}
    monkeypatch.setattr(ae, "_openpublica_item", lambda mm, ns, ids: dict(thin))
    ns = argparse.Namespace(
        meetings=str(meetings), out=str(out), cap_usd=1.0, key="GEMINI_TEST_KEY",
        transcripts_from="openpublica", allow_gemini=allow_gemini,
    )
    ae.run_batch(ns)
    return json.loads(out.read_text())


def test_batch_leaves_thin_meeting_out_without_allow_gemini(monkeypatch, tmp_path) -> None:
    rows = _batch(monkeypatch, tmp_path, allow_gemini=False)
    assert rows[0]["status"] == "skipped_openpublica_text_thin"
    assert rows[0]["fallback_reason"] == "openpublica_text_thin" and rows[0]["words_per_minute"] == 12.0
    assert rows[0]["transcript_source"] is None


def test_batch_hands_thin_meeting_to_the_gemini_path_with_its_reason(monkeypatch, tmp_path) -> None:
    rows = _batch(monkeypatch, tmp_path, allow_gemini=True)
    # it reaches the Gemini section (here it stops at the length check, before any request), carrying why
    assert rows[0]["status"] == "skipped_no_length"
    assert rows[0]["fallback_reason"] == "openpublica_text_thin" and rows[0]["words_per_minute"] == 12.0
    assert rows[0]["status"] != "skipped_no_openpublica_speakers"
