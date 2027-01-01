"""Offline tests for the Pass 2 bronze loader (#3076): stable keys, turn numbering, failed reports skipped."""

import json
from datetime import UTC, datetime

import pytest
from llm.claude import load_pass2 as lp

TRANSCRIPT = (
    "120 | s1:S2 | public | Etter | I am against this data center.\n"
    "5 | s1:S1 | official | - | We'll call the meeting to order.\n"
)


def _write(tmp_path, stamp, passed=True):
    d = tmp_path / "abc123"
    d.mkdir(exist_ok=True)
    (d / "transcribe-1-snapped.txt").write_text(TRANSCRIPT)
    f = d / f"pass2-v1-{stamp}-report.json"
    f.write_text(
        json.dumps(
            {
                "video_id": "abc123",
                "prompt_version": "pass2-v1",
                "transcript": "/elsewhere/abc123/transcribe-1-snapped.txt",
                "passed": passed,
                "model_used": "claude-haiku-5-5",
                "cost_usd": 0.008,
            }
        )
    )
    return f


def test_run_at_from_name(tmp_path):
    f = _write(tmp_path, "20261210T235106Z")
    assert lp.run_at_from_name(f) == datetime(2026, 12, 10, 23, 51, 6, tzinfo=UTC)


def test_batch_hash_suffix_accepted_and_missing_stamp_rejected(tmp_path):
    d = tmp_path / "batch123"
    d.mkdir()
    (d / "transcribe-1-snapped.txt").write_text(TRANSCRIPT)
    f = d / "pass2-v5-20270101T221453Z-231896240da-report.json"
    f.write_text(
        json.dumps(
            {
                "video_id": "batch123",
                "prompt_version": "pass2-v5",
                "transcript": "/elsewhere/batch123/transcribe-1-snapped.txt",
                "passed": True,
                "model_used": "claude-haiku-5-5",
                "cost_usd": 0.005,
            }
        )
    )
    assert lp.run_at_from_name(f) == datetime(2027, 1, 1, 22, 14, 53, tzinfo=UTC)
    reports, turns, problems = lp.collect(tmp_path, include_failed=False)
    assert problems == []
    assert len(reports) == 1
    assert reports[0]["source_file"] == "batch123/pass2-v5-20270101T221453Z-231896240da-report.json"
    assert len(turns) == 2

    bad = d / "pass2-old-report.json"
    bad.write_text("{}")
    with pytest.raises(ValueError, match="no run stamp in the file name"):
        lp.run_at_from_name(bad)


def test_turns_numbered_in_time_order_and_names_kept(tmp_path):
    _write(tmp_path, "20261210T235106Z")
    reports, turns, problems = lp.collect(tmp_path, include_failed=False)
    assert problems == []
    assert [t["turn_id"] for t in turns] == ["T1", "T2"]
    assert turns[0]["start_seconds"] == 5 and turns[0]["speaker_name"] is None
    assert turns[1]["speaker_name"] == "Etter"
    assert reports[0]["transcript_id"] == "transcribe-1-snapped"


def test_failed_report_skipped_unless_asked(tmp_path):
    _write(tmp_path, "20261210T235106Z", passed=False)
    assert lp.collect(tmp_path, include_failed=False)[0] == []
    assert len(lp.collect(tmp_path, include_failed=True)[0]) == 1


def test_same_transcript_loaded_once_for_two_runs(tmp_path):
    _write(tmp_path, "20261210T235106Z")
    _write(tmp_path, "20261210T235906Z")
    reports, turns, _ = lp.collect(tmp_path, include_failed=False)
    assert len(reports) == 2 and len(turns) == 2


def test_an_openpublica_meeting_loads_under_its_openpublica_id(tmp_path):
    """#3217: a meeting read from its OpenPublica recording keeps video_id 'openpublica:<id>', the id the scorer and the
    marts use, from its report to its turns."""
    vid = "openpublica:6a5d54cd439b9faf41408925"
    d = tmp_path / vid
    d.mkdir()
    (d / "transcribe-1.txt").write_text(TRANSCRIPT)
    (d / "pass2-v1-20261211T101500Z-report.json").write_text(
        json.dumps(
            {
                "video_id": vid,
                "prompt_version": "pass2-v1",
                "transcript": f"/elsewhere/{vid}/transcribe-1.txt",
                "passed": True,
                "model_used": "claude-haiku-5-5",
                "cost_usd": 0.01,
            }
        )
    )
    reports, turns, problems = lp.collect(tmp_path, include_failed=False)
    assert problems == []
    assert [r["video_id"] for r in reports] == [vid]
    assert reports[0]["source_file"] == f"{vid}/pass2-v1-20261211T101500Z-report.json"
    assert {t["video_id"] for t in turns} == {vid} and len(turns) == 2


def test_upserts_guard_loaded_at_against_unchanged_reruns_5452():
    """#5452: unchanged reruns must not overwrite loaded_at and inflate 24h speaker counts."""
    for sql, table, cols, key in (
        (lp.REPORT_UPSERT, lp.REPORT_TABLE, lp.REPORT_COLS, ("video_id", "prompt_version", "run_at")),
        (lp.TURN_UPSERT, lp.TURN_TABLE, lp.TURN_COLS, ("video_id", "transcript_id", "turn_id")),
    ):
        assert f"INSERT INTO {table} AS target " in sql
        assert "DO UPDATE SET " in sql
        assert " WHERE " in sql
        _prefix, where_clause = sql.split(" WHERE ", 1)
        for col in cols:
            clause = f"target.{col} IS DISTINCT FROM excluded.{col}"
            if col in key:
                assert clause not in where_clause
            else:
                assert clause in where_clause

