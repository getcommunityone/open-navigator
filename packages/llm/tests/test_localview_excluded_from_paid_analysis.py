"""#1660: LocalView videos are tracked but kept out of paid analysis unless opted in."""
from __future__ import annotations

import sys
import types

import pytest
from llm.gemini import analyze_backlog as ab
from llm.gemini import browser_policy_analysis as bpa
from llm.gemini import meeting_transcript_policy as mtp


def test_backlog_sql_excludes_localview_by_default():
    assert ab.LOCALVIEW_EXCLUSION in ab.PENDING_BY_JURISDICTION_SQL
    assert "<> 'localview'" in ab.PENDING_BY_JURISDICTION_SQL


class _Cur:
    def __init__(self, sink):
        self.sink = sink

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.sink.append(sql)

    def fetchall(self):
        return []


class _Conn:
    def __init__(self, sink):
        self.sink = sink

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def cursor(self, *a, **k):
        return _Cur(self.sink)

    def close(self):
        pass


@pytest.fixture()
def captured_sql(monkeypatch):
    sink: list[str] = []
    fake = types.ModuleType("psycopg2")
    fake.connect = lambda *a, **k: _Conn(sink)
    extras = types.ModuleType("psycopg2.extras")
    extras.RealDictCursor = object
    fake.extras = extras
    monkeypatch.setitem(sys.modules, "psycopg2", fake)
    monkeypatch.setitem(sys.modules, "psycopg2.extras", extras)
    return sink


def _main_query(sink: list[str]) -> str:
    return next(s for s in sink if "event_youtube_with_jurisdiction" in s)


def test_fetch_pending_plans_toggles_localview(captured_sql):
    ab.fetch_pending_plans("postgresql://x@localhost/db")
    assert "<> 'localview'" in _main_query(captured_sql)
    captured_sql.clear()
    ab.fetch_pending_plans("postgresql://x@localhost/db", include_localview=True)
    assert "<> 'localview'" not in _main_query(captured_sql)


def test_fetch_videos_toggles_localview(captured_sql):
    bpa.fetch_videos("postgresql://x@localhost/db", "tuscaloosa_0177256")
    assert "<> 'localview'" in _main_query(captured_sql)
    captured_sql.clear()
    bpa.fetch_videos("postgresql://x@localhost/db", "tuscaloosa_0177256", include_localview=True)
    assert "<> 'localview'" not in _main_query(captured_sql)


def test_single_video_request_is_not_filtered(captured_sql):
    bpa.fetch_videos("postgresql://x@localhost/db", "tuscaloosa_0177256", video_id="abc123")
    assert "<> 'localview'" not in _main_query(captured_sql)


def test_cli_flags_default_off():
    assert mtp.build_parser().parse_args([]).include_localview is False
    assert mtp.build_parser().parse_args(["--include-localview"]).include_localview is True
    assert ab.build_parser().parse_args([]).include_localview is False
