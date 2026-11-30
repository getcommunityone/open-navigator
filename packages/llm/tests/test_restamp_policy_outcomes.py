from __future__ import annotations

import json
from unittest.mock import MagicMock

from llm.gemini import restamp_policy_outcomes as restamp
from llm.gemini import transcript_cache_paths as cache_paths

VIDEO_ID = "abcdefghijk"
OTHER_VIDEO = "lmnopqrstuv"


def _row(**overrides):
    return {
        "video_id": VIDEO_ID,
        "jurisdiction_id": "town",
        "title": "Council Meeting",
        "event_date": "2026-11-29",
        "error": "Could not parse meeting JSON",
        "transcript_source": restamp.BUG_EXCLUSION,
        **overrides,
    }


def _write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_analysis_title_collision_requires_matching_video_id(tmp_path, monkeypatch):
    path = _write_json(
        tmp_path / "02_analysis" / "council.json", {"video_id": OTHER_VIDEO}
    )
    monkeypatch.setattr(cache_paths, "resolve_analysis_path", lambda *a, **kw: path)

    assert restamp.find_analysis_file(tmp_path, _row(), "light") is None
    assert json.loads(path.read_text())["video_id"] == OTHER_VIDEO


def test_run_metadata_identifies_saved_failure(tmp_path, monkeypatch):
    path = _write_json(
        tmp_path / "02_analysis" / "council.json", {"_error": "Could not parse"}
    )
    _write_json(cache_paths.meta_path_for_analysis(path), {"video_id": VIDEO_ID})
    monkeypatch.setattr(cache_paths, "resolve_analysis_path", lambda *a, **kw: path)

    assert restamp.find_analysis_file(tmp_path, _row(), "light") == path


def test_transcript_title_collision_leaves_warehouse_untouched(tmp_path, monkeypatch):
    transcript = (
        tmp_path / "council.json",
        {"video_id": OTHER_VIDEO, "youtube": {"raw_text": "Captions"}},
    )
    monkeypatch.setattr(
        cache_paths, "load_local_transcript_payload", lambda *a, **kw: transcript
    )
    conn = MagicMock()

    assert (
        restamp._restore_transcript(conn, tmp_path, _row(), apply=True)
        == "no_local_copy"
    )
    conn.cursor.assert_not_called()


def test_transcript_restore_does_not_overwrite_worker_update(tmp_path, monkeypatch):
    transcript = (
        tmp_path / "council.json",
        {"video_id": VIDEO_ID, "youtube": {"raw_text": "Captions"}},
    )
    monkeypatch.setattr(
        cache_paths, "load_local_transcript_payload", lambda *a, **kw: transcript
    )
    conn = MagicMock()
    cursor = conn.cursor.return_value.__enter__.return_value
    cursor.rowcount = 0

    assert (
        restamp._restore_transcript(conn, tmp_path, _row(), apply=True) == "not_wiped"
    )
    query, params = cursor.execute.call_args.args
    assert "transcript_source = %(excluded)s" in query
    assert "has_transcript IS FALSE" in query
    assert "raw_text IS NULL AND segments IS NULL" in query
    assert params["video_id"] == VIDEO_ID


def test_requeue_does_not_overwrite_previous_archived_response(tmp_path, monkeypatch):
    path = _write_json(
        tmp_path / "02_analysis" / "council.json", {"_error": "Could not parse"}
    )
    dest = _write_json(
        restamp.failed_file_destination(path), {"_error": "An earlier failure"}
    )
    monkeypatch.setattr(restamp, "find_analysis_file", lambda *a, **kw: path)

    result = restamp.process_rows(
        MagicMock(),
        [_row()],
        cache_dir=tmp_path,
        requeue=frozenset({"parse_failed"}),
        apply=True,
    )

    assert result["actions"] == {"parse_failed:archive_exists": 1}
    assert json.loads(dest.read_text())["_error"] == "An earlier failure"
    assert json.loads(path.read_text())["_error"] == "Could not parse"


def test_concurrent_error_change_skips_cache_and_transcript_mutations(
    tmp_path, monkeypatch
):
    find_analysis = MagicMock()
    monkeypatch.setattr(restamp, "find_analysis_file", find_analysis)
    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value.fetchone.return_value = None

    result = restamp.process_rows(
        conn,
        [_row()],
        cache_dir=tmp_path,
        requeue=frozenset({"parse_failed"}),
        apply=True,
    )

    assert result["actions"] == {"parse_failed:error_changed": 1}
    find_analysis.assert_not_called()
