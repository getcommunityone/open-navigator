from __future__ import annotations

from llm.claude import load_pass2
from llm.gemini import audio_extract as ae


def _meeting(tmp_path, *names):
    d = tmp_path / "vid1"
    d.mkdir()
    for n in names:
        (d / n).write_text("0 | A | official | - | hello")
    return d


def test_an_unaligned_transcript_is_lined_up(tmp_path, monkeypatch):
    d = _meeting(tmp_path, "transcribe-20261225T000000Z-a.txt")

    def fake(ns):
        (d / "transcribe-20261225T000000Z-a-snapped.txt").write_text("0 | A | official | - | hello")
        return 0

    monkeypatch.setattr(ae, "run_compare", fake)
    assert load_pass2.snap_waiting(d) is True


def test_a_lined_up_transcript_is_left_alone(tmp_path, monkeypatch):
    d = _meeting(tmp_path, "transcribe-1-a.txt", "transcribe-1-a-snapped.txt")
    monkeypatch.setattr(ae, "run_compare", lambda ns: (_ for _ in ()).throw(AssertionError("ran")))
    assert load_pass2.snap_waiting(d) is False


def test_one_failure_does_not_stop_the_rest(tmp_path, monkeypatch):
    d = _meeting(tmp_path, "transcribe-1-a.txt")

    def boom(ns):
        raise RuntimeError("no database")

    monkeypatch.setattr(ae, "run_compare", boom)
    assert load_pass2.snap_waiting(d) is False
