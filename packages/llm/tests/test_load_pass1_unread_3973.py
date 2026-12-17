"""#3973: load_pass2 --pass1-unread loads a finished Pass 1 transcript's turns without a Pass 2 report. No database."""

from __future__ import annotations

import json
from pathlib import Path

from llm.claude import load_pass2

TRANSCRIPT = "0 | s1:S1 | official | Council President Jane Marks | Call to order.\n40 | s1:S2 | public | Bob Smith | I oppose the data center."


def _meeting(root: Path, vid: str, files: dict[str, str]) -> Path:
    d = root / vid
    d.mkdir(parents=True)
    for name, text in files.items():
        (d / name).write_text(text, encoding="utf-8")
    return d


def _report(passed: bool, transcript: str) -> str:
    return json.dumps({"video_id": "x", "prompt_version": "pass2-v1", "passed": passed, "transcript": transcript})


def test_unread_meeting_loads_the_newest_snapped_transcript(tmp_path: Path) -> None:
    _meeting(tmp_path, "unread1", {
        "transcribe-20261210_090000-snapped.txt": "0 | s1:S1 | official | - | Old copy.",
        "transcribe-20261212_090000-snapped.txt": TRANSCRIPT,
        "transcribe-20261212_090000.txt": TRANSCRIPT,
    })
    rows, meetings, problems = load_pass2.collect_unread(tmp_path, read_videos=[])
    assert meetings == 1 and problems == []
    assert {r["transcript_id"] for r in rows} == {"transcribe-20261212_090000-snapped"}
    assert [r["turn_id"] for r in rows] == ["T1", "T2"]  # numbered as Pass 2 numbers them
    assert all(set(load_pass2.TURN_COLS) <= set(r) for r in rows)


def test_read_meetings_and_unfinished_ones_are_left_out(tmp_path: Path) -> None:
    _meeting(tmp_path, "read1", {"transcribe-20261212_090000-snapped.txt": TRANSCRIPT})
    _meeting(tmp_path, "noSnap", {"transcribe-20261212_090000.txt": TRANSCRIPT})  # compare hasn't run: not finished
    rows, meetings, _ = load_pass2.collect_unread(tmp_path, read_videos=["read1"])
    assert rows == [] and meetings == 0


def test_same_rows_as_a_later_read_of_that_transcript(tmp_path: Path) -> None:
    d = _meeting(tmp_path, "vid", {"transcribe-20261212_090000-snapped.txt": TRANSCRIPT})
    unread, _, _ = load_pass2.collect_unread(tmp_path, read_videos=[])
    later = load_pass2.turn_rows("vid", d / "transcribe-20261212_090000-snapped.txt")
    key = lambda r: (r["video_id"], r["transcript_id"], r["turn_id"])
    assert [key(r) for r in unread] == [key(r) for r in later]


def test_main_dry_run_counts_unread_turns_only_with_the_flag(tmp_path: Path, monkeypatch) -> None:
    _meeting(tmp_path, "vid", {"transcribe-20261212_090000-snapped.txt": TRANSCRIPT})
    written = []
    monkeypatch.setattr(load_pass2, "write", lambda *a, **k: written.append(a) or (0, 0))
    assert load_pass2.main(["--dir", str(tmp_path), "--dry-run", "--pass1-unread"]) == 0
    assert load_pass2.main(["--dir", str(tmp_path)]) == 0
    assert written == []  # no reports and no flag: nothing to write
    assert load_pass2.main(["--dir", str(tmp_path), "--pass1-unread", "--database-url", "postgresql://fake"]) == 0
    (reports, turns, url) = written[0]
    assert reports == [] and len(turns) == 2 and url == "postgresql://fake"


def test_a_failed_report_does_not_hide_the_meeting(tmp_path: Path) -> None:
    _meeting(tmp_path, "vid", {
        "transcribe-20261212_090000-snapped.txt": TRANSCRIPT,
        "pass2-v1-20261213T000000Z-report.json": _report(False, "transcribe-20261212_090000-snapped.txt"),
    })
    reports, _, _ = load_pass2.collect(tmp_path, include_failed=False)
    assert reports == []
    rows, meetings, _ = load_pass2.collect_unread(tmp_path, read_videos={r["video_id"] for r in reports})
    assert meetings == 1 and len(rows) == 2
