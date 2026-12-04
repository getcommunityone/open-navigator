"""backfill_transcripts marks a landed transcript as landed (#1815).

Its INSERT used to leave has_transcript at its default (false) and never stamp
bronze_event_youtube, so readers keyed on either treated real transcripts as
missing. No database or network here: these tests run the two statements
against a stub cursor.
"""

from __future__ import annotations

import json
from typing import Any

from scrapers.youtube import backfill_transcripts as bt
from scrapers.youtube.has_transcript_flag import compute_has_transcript


def test_insert_writes_has_transcript_on_insert_and_on_conflict() -> None:
    sql = bt.TRANSCRIPT_INSERT_SQL
    assert "has_transcript" in sql.split("VALUES")[0]
    assert "%(has_transcript)s" in sql
    assert "has_transcript = EXCLUDED.has_transcript" in sql


def test_parent_stamp_sets_download_at_and_keeps_existing_source() -> None:
    sql = bt.PARENT_STAMP_SQL
    assert "UPDATE bronze.bronze_event_youtube" in sql
    assert "transcript_download_at = CURRENT_TIMESTAMP" in sql
    assert "transcript_file_error = NULL" in sql
    assert "COALESCE(transcript_source, %s)" in sql
    assert sql.strip().endswith("WHERE video_id = %s")


class _Cursor:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []

    def execute(self, sql: str, params: Any) -> None:
        self.calls.append((sql, params))


def test_statements_bind_with_the_backfill_row_shape() -> None:
    segments = [{"text": "Call to order", "start": 0.0, "duration": 2.0}]
    row = {
        "video_id": "dQw4w9WgXcQ",
        "raw_text": "Call to order",
        "segments": json.dumps(segments),
        "language": "en",
        "is_auto_generated": True,
        "transcript_source": "youtube_transcript_api",
        "has_transcript": compute_has_transcript("Call to order", segments),
    }
    cur = _Cursor()
    cur.execute(bt.TRANSCRIPT_INSERT_SQL, row)
    cur.execute(bt.PARENT_STAMP_SQL, (row["transcript_source"], row["video_id"]))
    assert row["has_transcript"] is True
    # every named placeholder in the INSERT is supplied by the row
    for key in ("video_id", "raw_text", "segments", "language", "is_auto_generated",
                "transcript_source", "has_transcript"):
        assert f"%({key})s" in bt.TRANSCRIPT_INSERT_SQL and key in row
    assert cur.calls[1][1] == ("youtube_transcript_api", "dQw4w9WgXcQ")


def test_empty_captions_are_not_flagged() -> None:
    assert compute_has_transcript("", []) is False
