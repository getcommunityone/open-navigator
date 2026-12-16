"""load_pass2 loads each turn's meeting-wide speaker label from the text-cue speaker map (#3396). No database."""

from __future__ import annotations

import json
from pathlib import Path

from llm.claude import load_pass2

TRANSCRIPT = "\n".join(
    [
        "0 | s1:S1 | official | Council President Jane Marks | Call to order.",
        "40 | s1:S2 | public | Bob Smith | I oppose the rezoning.",
        "1820 | s3:S3 | official | President Marks | Item four.",
        "1900 | s3:S1 | public | - | Thank you.",
    ]
)


def _transcript(tmp_path: Path) -> Path:
    path = tmp_path / "transcribe-20261212_101500.txt"
    path.write_text(TRANSCRIPT, encoding="utf-8")
    return path


def test_turns_take_the_meeting_label_from_the_speaker_map(tmp_path: Path) -> None:
    path = _transcript(tmp_path)
    (tmp_path / "transcribe-20261212_101500.speakers.json").write_text(
        json.dumps({"version": 1, "labels": {"s1:S1": "S1", "s1:S2": "S2", "s3:S3": "S1", "s3:S1": "S3"}}),
        encoding="utf-8",
    )
    rows = load_pass2.turn_rows("j4_vXWmIF2o", path)
    by_label = {r["speaker_label"]: r["speaker_meeting_label"] for r in rows}
    assert by_label == {"s1:S1": "S1", "s1:S2": "S2", "s3:S3": "S1", "s3:S1": "S3"}
    # the slice-local label stays on every row, for audit
    assert [r["speaker_label"] for r in rows] == ["s1:S1", "s1:S2", "s3:S3", "s3:S1"]
    assert all(set(load_pass2.TURN_COLS) <= set(r) for r in rows)


def test_without_a_map_the_meeting_label_is_null(tmp_path: Path) -> None:
    rows = load_pass2.turn_rows("j4_vXWmIF2o", _transcript(tmp_path))
    assert rows and all(r["speaker_meeting_label"] is None for r in rows)


def test_an_unreadable_map_counts_as_none(tmp_path: Path) -> None:
    path = _transcript(tmp_path)
    (tmp_path / "transcribe-20261212_101500.speakers.json").write_text("{not json", encoding="utf-8")
    assert load_pass2.meeting_labels(path) == {}
    (tmp_path / "transcribe-20261212_101500.speakers.json").write_text('{"labels": ["s1:S1"]}', encoding="utf-8")
    assert load_pass2.meeting_labels(path) == {}


def test_the_table_gains_the_column_on_an_existing_warehouse() -> None:
    assert "ADD COLUMN IF NOT EXISTS speaker_meeting_label text" in load_pass2.CREATE_SQL
    assert "speaker_meeting_label" in load_pass2.TURN_UPSERT
