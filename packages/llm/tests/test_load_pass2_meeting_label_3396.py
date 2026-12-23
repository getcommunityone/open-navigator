"""load_pass2 loads each turn's meeting-wide speaker label, worked out from the transcript's text (#3396). No database."""

from __future__ import annotations

from pathlib import Path

import pytest
from llm.claude import load_pass2

TRANSCRIPT = "\n".join(
    [
        "0 | s1:S1 | official | Council President Jane Marks | Call to order.",
        "40 | s1:S2 | public | Bob Smith | I oppose the rezoning.",
        "1820 | s3:S3 | official | President Marks | Item four.",
        "1900 | s3:S1 | public | - | Thank you.",
    ]
)


@pytest.mark.parametrize("name", ["transcribe-20261212_101500.txt", "transcribe-20261212_101500-snapped.txt"])
def test_turns_take_the_meeting_label(tmp_path: Path, name: str) -> None:
    """Pass 2 reads the caption-timed ``-snapped`` copy, which has no speaker map file beside it."""
    path = tmp_path / name
    path.write_text(TRANSCRIPT, encoding="utf-8")
    rows = load_pass2.turn_rows("j4_vXWmIF2o", path)
    # President Marks in the first and third slice is one person; the unnamed speaker stays their own
    assert [r["speaker_meeting_label"] for r in rows] == ["S1", "S2", "S1", "S3"]
    # the slice-local label stays on every row, for audit
    assert [r["speaker_label"] for r in rows] == ["s1:S1", "s1:S2", "s3:S3", "s3:S1"]
    assert all(set(load_pass2.TURN_COLS) <= set(r) for r in rows)


def test_the_table_gains_the_column_on_an_existing_warehouse() -> None:
    # added through the lock-safe helper, not an ALTER in the start-up SQL (#2345)
    assert load_pass2.TURN_NEW_COLUMNS == {"speaker_meeting_label": "text"}
    assert "ADD COLUMN" not in load_pass2.CREATE_SQL
    assert "speaker_meeting_label" in load_pass2.TURN_UPSERT
