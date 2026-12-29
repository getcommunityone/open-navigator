"""Tests for daily 24h batch-job status reporting and read-only free Gemini log tail (#5315)."""

from __future__ import annotations

import asyncio
import os
import time
from pathlib import Path
from typing import Any, Self

import pytest

import api.batch_jobs.batch_job_db as db
import api.routes.batch_jobs as bj


def test_stage_report_row_accepts_optional_24h_fields() -> None:
    videos = bj.StageReportRow(scope="ALL", stage="videos", done=100, total=100, added_24h=15)
    assert videos.added_24h == 15
    assert videos.discover_found_24h is None

    discover = bj.StageReportRow(
        scope="ALL",
        stage="discover",
        done=50,
        total=100,
        searched_24h=20,
        discover_found_24h=2,
    )
    assert discover.discover_found_24h == 2
    assert discover.added_24h is None


class _FakeCursor:
    def __init__(self, responses: dict[str, Any], seen_sql: list[str] | None = None) -> None:
        self._responses = responses
        self._seen_sql = seen_sql
        self._last: Any = None

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_exc: object) -> bool:
        return False

    def execute(self, sql: str) -> None:
        if self._seen_sql is not None:
            self._seen_sql.append(sql)
        for key, value in self._responses.items():
            if key in sql:
                if isinstance(value, Exception):
                    raise value
                self._last = value
                return
        self._last = 0

    def fetchone(self) -> tuple[int]:
        return (int(self._last),)


class _FakeConn:
    def __init__(self, responses: dict[str, Any]) -> None:
        self._responses = responses
        self.rollbacks = 0
        self.seen_sql: list[str] = []

    def cursor(self) -> _FakeCursor:
        return _FakeCursor(self._responses, self.seen_sql)

    def rollback(self) -> None:
        self.rollbacks += 1


def test_stage_added_24h_all_sums_and_degrades_on_error() -> None:
    conn = _FakeConn(
        {
            "bronze_event_youtube WHERE": 120,
            "bronze_openpublica_transcript": 35,
            "bronze_event_youtube_transcript": RuntimeError("missing table"),
            "HAVING BOOL_AND(loaded_at IS NOT NULL)": 1566,
            "bronze_meeting_pass2_turn": 117,
        }
    )
    out = db._stage_added_24h_all(conn)
    assert out == {
        "videos": 120,
        "transcripts": 35,
        "discover_found": 1566,
        "transcripts_diarized": 117,
    }
    assert conn.rollbacks == 1
    assert not any("_scraped" in sql for sql in conn.seen_sql)
    discover_sql = next(sql for sql in conn.seen_sql if "HAVING BOOL_AND(loaded_at IS NOT NULL)" in sql)
    assert "NULLIF(BTRIM(jurisdiction_id), '') IS NOT NULL" in discover_sql


def test_stage_added_24h_discover_error_rolls_back_cleanly() -> None:
    conn = _FakeConn({"HAVING BOOL_AND(loaded_at IS NOT NULL)": RuntimeError("query failed")})
    out = db._stage_added_24h_all(conn)
    assert "discover_found" not in out
    assert conn.rollbacks == 1


def test_stage_added_24h_exception_preserves_state_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    """Regression: a failure in _stage_added_24h_all must not raise TypeError or drop state rows."""

    class _StubCursor:
        def __enter__(self) -> Self:
            return self

        def __exit__(self, *_exc: object) -> bool:
            return False

        def execute(self, *_args: object, **_kwargs: object) -> None:
            pass

        def fetchall(self) -> list[tuple[Any, ...]]:
            return []

        def fetchone(self) -> tuple[int]:
            return (0,)

    class _StubConn:
        def __init__(self) -> None:
            self.rollbacks = 0

        def cursor(self) -> _StubCursor:
            return _StubCursor()

        def rollback(self) -> None:
            self.rollbacks += 1

    monkeypatch.setattr(db, "_stage_added_24h_all", lambda _c: (_ for _ in ()).throw(RuntimeError("boom")))
    monkeypatch.setattr(db, "_stage_timing", lambda *_a, **_k: {})
    monkeypatch.setattr(db, "_held_transcripts_by_state", lambda *_a, **_k: {})
    monkeypatch.setattr(db, "_readings_by_state", lambda *_a, **_k: {})
    monkeypatch.setattr(db, "_diarized_by_state", lambda *_a, **_k: {})
    monkeypatch.setattr(db, "_openpublica_places_by_state", lambda *_a, **_k: {})
    monkeypatch.setattr(db, "_held_videos_by_state", lambda *_a, **_k: {"AL": {"youtube": 5}})
    monkeypatch.setattr(db, "_discover_pace_24h", lambda _c: {"search": 0, "site": 0})
    monkeypatch.setattr(db, "_state_codes_with_data", lambda *_a, **_k: ["AL"], raising=False)

    conn = _StubConn()
    report = db.pipeline_stage_report(conn, cohort=None)
    scopes = {r["scope"] for r in report["rows"]}
    assert "ALL" in scopes
    assert "AL" in scopes
    assert conn.rollbacks >= 1


def test_gemini_free_daily_is_not_launchable() -> None:
    assert "gemini-free-daily" not in bj._LAUNCH_STEPS


def test_launch_log_gemini_free_daily_absent(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(bj, "_repo_root", lambda: tmp_path)
    out = asyncio.run(bj.launch_log(step="gemini-free-daily", lines=10))
    assert out.step == "gemini-free-daily"
    assert out.lines == []
    assert out.path == ""


def test_launch_log_gemini_free_daily_live_and_idle(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(bj, "_repo_root", lambda: tmp_path)
    log_path = tmp_path / "data" / "cache" / "gemini_free_daily" / "free_daily.log"
    log_path.parent.mkdir(parents=True)
    log_path.write_text("line 1\nline 2\nline 3\n", encoding="utf-8")

    live = asyncio.run(bj.launch_log(step="gemini-free-daily", lines=2))
    assert live.is_live is True
    assert live.path == "data/cache/gemini_free_daily/free_daily.log"
    assert live.lines == ["line 2", "line 3"]
    assert live.ended_reason == ""

    old = time.time() - 600
    os.utime(log_path, (old, old))
    idle = asyncio.run(bj.launch_log(step="gemini-free-daily", lines=2))
    assert idle.is_live is False
    assert "idle" in idle.ended_reason
