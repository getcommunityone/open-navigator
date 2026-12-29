"""#5447: Stage 4 (transcripts_diarized) per-meeting timing in _stage_timing."""

from __future__ import annotations

from datetime import datetime, timezone
from unittest import mock

import api.batch_jobs.batch_job_db as bdb


def _recording_conn(*, diarized_row=None, raise_on_diarized: bool = False):
    calls: list[tuple[str, object]] = []
    last_sql = {"text": ""}

    cursor = mock.MagicMock()

    def execute(sql: str, params=None) -> None:
        last_sql["text"] = sql
        calls.append((sql, params))
        if raise_on_diarized and "bronze_meeting_pass2_turn" in sql:
            raise RuntimeError("relation bronze.bronze_meeting_pass2_turn does not exist")

    def fetchone():
        sql = last_sql["text"]
        if "SHOW TimeZone" in sql:
            return ("UTC",)
        if "bronze_meeting_pass2_turn" in sql:
            return diarized_row
        return (None, None, None, None)

    cursor.execute.side_effect = execute
    cursor.fetchone.side_effect = fetchone
    ctx = mock.MagicMock()
    ctx.__enter__.return_value = cursor
    ctx.__exit__.return_value = False
    conn = mock.MagicMock()
    conn.cursor.return_value = ctx
    return conn, calls


def test_stage_timing_includes_transcripts_diarized_per_meeting_cadence() -> None:
    ts = datetime(2026, 12, 27, 14, 0, 0, tzinfo=timezone.utc)
    conn, calls = _recording_conn(diarized_row=(180.4, "vid_abc123", ts, 45.2))

    timing = bdb._stage_timing(conn)

    assert "transcripts_diarized" in timing
    diar = timing["transcripts_diarized"]
    assert diar["avg_seconds"] == 180.4
    assert diar["last_path"] == "vid_abc123"
    assert diar["last_at"] == ts.isoformat()
    assert diar["stale_seconds"] == 45.2
    assert diar["effective_seconds"] == 180.4

    diar_sql, diar_params = next((s, p) for s, p in calls if "bronze_meeting_pass2_turn" in s)
    assert "GROUP BY video_id" in diar_sql
    assert "MAX(loaded_at)" in diar_sql
    assert diar_params is None


def test_stage_timing_diarized_applies_cohort_filters() -> None:
    ts = datetime(2026, 12, 27, 14, 0, 0, tzinfo=timezone.utc)
    conn, calls = _recording_conn(diarized_row=(120.0, "vid_xyz", ts, 300.0))

    timing = bdb._stage_timing(conn, jid_filter=["tuscaloosa_0177256"], state_filter=["AL"])

    diar = timing["transcripts_diarized"]
    assert diar["effective_seconds"] == 300.0
    diar_sql, diar_params = next((s, p) for s, p in calls if "bronze_meeting_pass2_turn" in s)
    assert "public.meeting_reading" in diar_sql
    assert diar_params == (["tuscaloosa_0177256"], ["tuscaloosa_0177256"], ["AL"], ["AL"])


def test_stage_timing_diarized_degrades_when_table_missing() -> None:
    conn, _calls = _recording_conn(raise_on_diarized=True)

    timing = bdb._stage_timing(conn)

    assert timing["transcripts_diarized"] == {
        "avg_seconds": None,
        "last_path": "",
        "last_at": "",
        "stale_seconds": None,
        "effective_seconds": None,
    }
    conn.rollback.assert_called()
