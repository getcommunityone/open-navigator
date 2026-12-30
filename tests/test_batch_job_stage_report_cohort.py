"""Stage report cohort filters (data_centers jurisdiction ids, priority states)."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, List, Optional, Tuple
from unittest.mock import MagicMock

import pytest

from api.batch_jobs.batch_job_db import pipeline_stage_report
from api.batch_jobs.cohorts import PRIORITY_STATE_CODES


def _yt_row(st: str, vids_ok: int) -> Tuple[Any, ...]:
    ts = datetime(2026, 1, 1, tzinfo=timezone.utc)
    # Matches pipeline_stage_report SELECT (#755 light + full stamps).
    return (
        st,
        vids_ok,  # vids_ok
        0,  # vids_fail
        vids_ok,  # analyses_light
        0,  # analysis_light_err
        vids_ok,  # reports_light
        0,  # report_light_err
        0,  # analyses_full
        0,  # analysis_full_err
        0,  # reports_full
        0,  # report_full_err
        ts,  # last_video
        ts,  # last_analysis_light
        ts,  # last_report_light
        None,  # last_analysis_full
        None,  # last_report_full
    )


def _params_filtered(params: Optional[tuple]) -> bool:
    """True when either jurisdiction_id or state_code filter arrays are set."""
    if params is None:
        return False
    # (jf_a, jf_b, sf_a, sf_b) for youtube / transcripts; discover varies.
    return any(p is not None for p in params)


class _RecordingCursor:
    def __init__(self, *, filtered_yt_ok: int, national_yt_ok: int) -> None:
        self.calls: List[Tuple[str, Optional[tuple]]] = []
        self._filtered_yt_ok = filtered_yt_ok
        self._national_yt_ok = national_yt_ok

    def execute(self, sql: str, params: Optional[tuple] = None) -> None:
        self.calls.append((sql, params))

    def fetchall(self) -> list:
        sql, params = self.calls[-1]
        cohort_filtered = _params_filtered(params)
        ok = self._filtered_yt_ok if cohort_filtered else self._national_yt_ok
        # Held transcripts / readings / Open Publica places (#3005): covered in their own test.
        if "(#3005)" in sql:
            return []
        # Videos stage aggregate (stamps).
        if "AS vids_ok" in sql and "bronze_event_youtube" in sql:
            return [_yt_row("AL", ok), _yt_row("TX", 0 if cohort_filtered else 50)]
        # Transcripts stage over the same attempted YouTube set (#683).
        if "bronze_event_youtube_transcript" in sql and "bronze_event_youtube" in sql:
            return [
                ("AL", max(ok, 1), ok, ""),
                ("TX", 0 if cohort_filtered else 50, 0 if cohort_filtered else 40, ""),
            ]
        if "discover" in sql or "counties_scraped" in sql or "int_jurisdictions" in sql:
            return []
        if "percentile_cont" in sql:
            return [(60.0, "/p", datetime.now(timezone.utc), 0.0)]
        return []

    def fetchone(self) -> Optional[tuple]:
        # The warehouse session zone: naive stamps are Chicago wall time (#3343).
        sql, _ = self.calls[-1]
        return ("America/Chicago",) if sql.strip() == "SHOW TimeZone" else None

    def __enter__(self) -> "_RecordingCursor":
        return self

    def __exit__(self, *args: object) -> None:
        return None


@contextmanager
def _mock_conn(cursor: _RecordingCursor):
    conn = MagicMock()
    conn.cursor.return_value = cursor
    yield conn


def _all_stage(report: dict, stage: str) -> tuple[int, int]:
    row = next(
        r for r in report["rows"] if r["scope"] == "ALL" and r["stage"] == stage
    )
    return int(row["done"]), int(row["total"])


def test_pipeline_stage_report_data_centers_smaller_all_rollup(monkeypatch: pytest.MonkeyPatch):
    dc_jids = ["county_01001", "municipality_0107000"]
    monkeypatch.setattr(
        "api.batch_jobs.cohorts.data_center_jurisdiction_ids",
        lambda _conn: set(dc_jids),
    )

    cur = _RecordingCursor(filtered_yt_ok=5, national_yt_ok=200)
    with _mock_conn(cur) as conn:
        national = pipeline_stage_report(conn, cohort=None)
        filtered = pipeline_stage_report(conn, cohort="data_centers")

    yt_stamp_calls = [
        c
        for c in cur.calls
        if "AS vids_ok" in c[0] and "bronze_event_youtube" in c[0]
    ]
    assert len(yt_stamp_calls) == 2
    assert set(yt_stamp_calls[1][1][0]) == set(dc_jids)
    assert yt_stamp_calls[1][1][0] == yt_stamp_calls[1][1][1]
    # state filter unused for data_centers
    assert yt_stamp_calls[1][1][2] is None

    vid_f, tot_f = _all_stage(filtered, "videos")
    vid_n, tot_n = _all_stage(national, "videos")
    assert vid_f <= vid_n
    tx_f, tx_tot_f = _all_stage(filtered, "transcripts")
    tx_n, tx_tot_n = _all_stage(national, "transcripts")
    # Transcripts share the YouTube attempted population — not the events union.
    assert tx_tot_f <= tot_f or tx_tot_f == tx_f  # attempted-sized (or clamp)
    assert tx_tot_f < tx_tot_n or tx_f <= tx_n
    assert set(filtered["states"]) <= {"AL", "TX"}


def test_pipeline_stage_report_priority_filters_by_state(monkeypatch: pytest.MonkeyPatch):
    cur = _RecordingCursor(filtered_yt_ok=7, national_yt_ok=200)
    with _mock_conn(cur) as conn:
        national = pipeline_stage_report(conn, cohort=None)
        filtered = pipeline_stage_report(conn, cohort="priority")

    yt_stamp_calls = [
        c
        for c in cur.calls
        if "AS vids_ok" in c[0] and "bronze_event_youtube" in c[0]
    ]
    assert len(yt_stamp_calls) == 2
    assert yt_stamp_calls[1][1][0] is None  # no jid filter
    assert set(yt_stamp_calls[1][1][2]) == set(PRIORITY_STATE_CODES)
    assert _all_stage(filtered, "videos")[0] <= _all_stage(national, "videos")[0]


def test_transcripts_sql_uses_youtube_not_events_union(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(
        "api.batch_jobs.cohorts.data_center_jurisdiction_ids",
        lambda _conn: {"county_01001"},
    )
    cur = _RecordingCursor(filtered_yt_ok=3, national_yt_ok=100)
    with _mock_conn(cur) as conn:
        pipeline_stage_report(conn, cohort="data_centers")

    tx_sql = [
        c[0]
        for c in cur.calls
        if "bronze_event_youtube_transcript" in c[0]
    ]
    assert tx_sql, "expected a transcripts query"
    assert all("int_events_union" not in s for s in tx_sql)
    assert any("transcript_download_at IS NOT NULL" in s for s in tx_sql)


# --- #3005: every transcript source, Jev readings, Open Publica places ----------------------------------------------


class _SourcesCursor(_RecordingCursor):
    def fetchall(self) -> list:
        sql, _ = self.calls[-1]
        ts = datetime(2026, 12, 9, 22, 0)
        if "-- held_transcripts" in sql:
            return [("AL", 100, 20, ts), ("??", 5, 0, ts)]
        if "-- held_openpublica" in sql:
            return [("AL", 30, ts)]
        if "-- held_internet_archive" in sql:
            return [("AL", 6, ts), ("??", 4, ts)]
        if "-- analysis_readings" in sql:
            return [("AL", 80, 45, datetime(2026, 12, 9, 23, 0))]
        if "-- openpublica_places" in sql:
            return [("AL", 7)]
        return super().fetchall()


@pytest.fixture(autouse=True)
def _clear_slow_counts():
    from api.batch_jobs import batch_job_db

    batch_job_db._slow_counts_cache.clear()
    batch_job_db._SESSION_TZ.clear()
    yield
    batch_job_db._slow_counts_cache.clear()
    batch_job_db._SESSION_TZ.clear()


def _all_row(report: dict, stage: str) -> dict:
    return next(r for r in report["rows"] if r["scope"] == "ALL" and r["stage"] == stage)


def test_transcripts_count_every_source_once():
    cur = _SourcesCursor(filtered_yt_ok=0, national_yt_ok=10)
    with _mock_conn(cur) as conn:
        report = pipeline_stage_report(conn, cohort=None)
    tx = _all_row(report, "transcripts")
    # LocalView 100 + 5 state-less, YouTube captions 20, Open Publica 30, archive.org 6 + 4 with no town yet (#5706)
    assert {b["entity"]: b["done"] for b in tx["breakdown"]} == {
        "youtube": 20, "localview": 105, "openpublica": 30, "internet_archive": 10,
    }
    assert tx["done"] == 165
    assert tx["total"] >= tx["done"]  # plus attempted YouTube videos still without a transcript
    # 22:00 Chicago wall time is served as 04:00 UTC the next day (#3343).
    assert tx["last_at"] == "2026-12-10T04:00:00+00:00"
    al = next(r for r in report["rows"] if r["scope"] == "AL" and r["stage"] == "transcripts")
    assert al["done"] == 156


def test_analysis_light_counts_jev_readings_and_lite_stamps():
    cur = _SourcesCursor(filtered_yt_ok=0, national_yt_ok=10)
    with _mock_conn(cur) as conn:
        report = pipeline_stage_report(conn, cohort=None)
    an = _all_row(report, "analyses_light")
    assert an["done"] == 80  # meetings with a Jev reading or a lite stamp, each once
    assert {b["entity"]: b["done"] for b in an["breakdown"]} == {"jev": 45, "lite": 60}  # lite = AL 10 + TX 50 stamps
    assert an["last_at"] == "2026-12-10T05:00:00+00:00"
    # reports light stays over the lite Part 1 stamps it is built from
    assert _all_row(report, "reports_light")["total"] == 60


def test_discover_shows_openpublica_places_beside_the_channel_count():
    cur = _SourcesCursor(filtered_yt_ok=0, national_yt_ok=10)
    with _mock_conn(cur) as conn:
        report = pipeline_stage_report(conn, cohort=None)
    disc = _all_row(report, "discover")
    assert {b["entity"]: b["done"] for b in disc["breakdown"]}.get("openpublica") == 7
    assert disc["done"] == 0  # Open Publica places don't count as a found channel


def test_jurisdiction_filter_reaches_the_new_counts(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("api.batch_jobs.cohorts.data_center_jurisdiction_ids", lambda _conn: {"county_01001"})
    cur = _SourcesCursor(filtered_yt_ok=3, national_yt_ok=10)
    with _mock_conn(cur) as conn:
        pipeline_stage_report(conn, cohort="data_centers")
    tagged = [c for c in cur.calls if "(#3005)" in c[0]]
    assert len(tagged) == 4
    for sql, params in tagged:
        assert params[0] == ["county_01001"] or set(params[0]) == {"county_01001"}, sql


class _VideosCursor(_SourcesCursor):
    def fetchall(self) -> list:
        sql, _ = self.calls[-1]
        if "-- held_videos" in sql:
            return [("AL", "youtube", 300), ("AL", "granicus", 40), ("TX", "swagit", 5), ("??", "youtube", 9),
                    ("AL", "facebook", 0)]
        return super().fetchall()


def test_videos_row_counts_every_video_by_platform():
    """Owner, 2026-12-13 (#3475): Videos was caption fetches, so Transcripts looked bigger than the videos."""
    cur = _VideosCursor(filtered_yt_ok=0, national_yt_ok=10)
    with _mock_conn(cur) as conn:
        report = pipeline_stage_report(conn, cohort=None)
    vids = _all_row(report, "videos")
    assert [(b["entity"], b["done"]) for b in vids["breakdown"]] == [("youtube", 309), ("granicus", 40), ("swagit", 5)]
    assert vids["done"] == vids["total"] == 354  # state-less YouTube videos count in ALL only
    al = next(r for r in report["rows"] if r["scope"] == "AL" and r["stage"] == "videos")
    assert al["done"] == 340 and {b["entity"] for b in al["breakdown"]} == {"youtube", "granicus"}
    # Transcripts never outgrow the videos they come from
    assert _all_row(report, "transcripts")["done"] <= vids["done"]


def test_videos_sql_skips_held_youtube_ids_in_the_openpublica_leg_and_takes_the_filter(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("api.batch_jobs.cohorts.data_center_jurisdiction_ids", lambda _conn: {"county_01001"})
    cur = _VideosCursor(filtered_yt_ok=3, national_yt_ok=10)
    with _mock_conn(cur) as conn:
        pipeline_stage_report(conn, cohort="data_centers")
    (sql, params), = [c for c in cur.calls if "-- held_videos" in c[0]]
    assert params[0] == ["county_01001"] or set(params[0]) == {"county_01001"}
    # an Open Publica meeting whose YouTube video we already hold is skipped there
    assert "m.video_id IS NULL" in sql and "bronze_events_localview l" in sql
    assert "bronze_manual_recording" in sql


def test_videos_row_falls_back_to_caption_stamps_without_the_count():
    cur = _RecordingCursor(filtered_yt_ok=0, national_yt_ok=10)
    with _mock_conn(cur) as conn:
        report = pipeline_stage_report(conn, cohort=None)
    vids = _all_row(report, "videos")
    assert "breakdown" not in vids and vids["total"] >= vids["done"]


# --- #3493, #5706: speaker-labelled transcripts, from every source ----------------------------------------------------


class _DiarizedCursor(_SourcesCursor):
    def fetchall(self) -> list:
        sql, _ = self.calls[-1]
        if "-- tables_present" in sql:
            return [("bronze.bronze_meeting_pass2_turn",), ("bronze.bronze_openpublica_transcript",)]
        if "-- transcripts_diarized" in sql:
            ts, new = datetime(2026, 12, 13, 15, 0), datetime(2026, 12, 14, 3, 0)
            return [
                ("AL", None, 40, 60, 5, new), ("AL", "gemini", 25, 25, 5, ts), ("AL", "openpublica_labels", 21, 41, 0, new),
                ("??", None, 2, 2, 1, ts), ("??", "gemini", 2, 2, 1, ts),
            ]
        return super().fetchall()


def test_speaker_labelled_step_follows_transcripts():
    """Owner, 2026-12-13 (#3493): "we need to add a step that includes diarization of the transcript / gemini"."""
    cur = _DiarizedCursor(filtered_yt_ok=0, national_yt_ok=10)
    with _mock_conn(cur) as conn:
        report = pipeline_stage_report(conn, cohort=None)
    stages = [r["stage"] for r in report["rows"] if r["scope"] == "ALL"]
    assert stages.index("transcripts_diarized") == stages.index("transcripts") + 1
    d = _all_row(report, "transcripts_diarized")
    assert d["done"] == 42  # AL 40 + 2 with no place yet
    assert d["total"] == _all_row(report, "transcripts")["done"]  # out of the transcripts held
    al = next(r for r in report["rows"] if r["scope"] == "AL" and r["stage"] == "transcripts_diarized")
    assert al["done"] == 40


def test_speaker_labelled_step_lists_its_sources():
    """Owner, 2026-12-30 (#5706): show the VidNavigator and Open Publica speaker steps on the page."""
    cur = _DiarizedCursor(filtered_yt_ok=0, national_yt_ok=10)
    with _mock_conn(cur) as conn:
        report = pipeline_stage_report(conn, cohort=None)
    d = _all_row(report, "transcripts_diarized")
    # 27 + 21 is more than the 42 meetings: some have both, and the step counts a meeting once
    assert [(s["key"], s["done"], s["total"], s["added_24h"]) for s in d["sources"]] == [
        ("gemini", 27, 125, 6), ("openpublica_labels", 21, 41, 0),
    ]
    assert d["added_24h"] == 6 and d["last_at"] == max(s["last_at"] for s in d["sources"])
    al = next(r for r in report["rows"] if r["scope"] == "AL" and r["stage"] == "transcripts_diarized")
    assert [s["done"] for s in al["sources"]] == [25, 21]


def test_speaker_labelled_step_honours_the_filter(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("api.batch_jobs.cohorts.data_center_jurisdiction_ids", lambda _conn: {"county_01001"})
    cur = _DiarizedCursor(filtered_yt_ok=3, national_yt_ok=10)
    with _mock_conn(cur) as conn:
        pipeline_stage_report(conn, cohort="data_centers")
    sql, params = next(c for c in cur.calls if "-- transcripts_diarized" in c[0])
    assert params[0] == ["county_01001"] or set(params[0]) == {"county_01001"}, sql


# --- #678: stage timing follows the cohort ---------------------------------------------------------------------------


def _timing_calls(cur: _RecordingCursor) -> list:
    return [c for c in cur.calls if "percentile_cont" in c[0]]


def test_stage_timing_is_national_without_a_cohort():
    cur = _RecordingCursor(filtered_yt_ok=0, national_yt_ok=10)
    with _mock_conn(cur) as conn:
        report = pipeline_stage_report(conn, cohort=None)
    calls = _timing_calls(cur)
    assert calls and all(params is None for _sql, params in calls)
    assert report["scope"] == "all"


def test_stage_timing_follows_the_data_centers_cohort(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("api.batch_jobs.cohorts.data_center_jurisdiction_ids", lambda _conn: {"county_01001"})
    cur = _RecordingCursor(filtered_yt_ok=3, national_yt_ok=10)
    with _mock_conn(cur) as conn:
        report = pipeline_stage_report(conn, cohort="data_centers")
    calls = _timing_calls(cur)
    # videos, transcripts, transcripts_diarized, light and full analyses and reports: every stage's pace is scoped
    assert len(calls) == 7
    for sql, params in calls:
        assert params is not None and list(params[0]) == ["county_01001"] and params[2] is None, sql
        assert sql.count("%s") == 4
    tx_sql = next(sql for sql, _ in calls if "bronze_event_youtube_transcript" in sql)
    assert "t.video_id IN (SELECT y.video_id FROM bronze.bronze_event_youtube y" in tx_sql
    diar_sql = next(sql for sql, _ in calls if "bronze_meeting_pass2_turn" in sql)
    assert "public.meeting_reading" in diar_sql
    assert report["scope"] == "data_centers"


def test_stage_timing_follows_the_priority_states():
    cur = _RecordingCursor(filtered_yt_ok=3, national_yt_ok=10)
    with _mock_conn(cur) as conn:
        pipeline_stage_report(conn, cohort="priority")
    for sql, params in _timing_calls(cur):
        assert params[0] is None and set(params[2]) == set(PRIORITY_STATE_CODES), sql


def test_plan_cache_key_is_the_batch_config_not_the_cohort():
    """#678: a running batch's plan comes from its own states; the dashboard cohort is documented as not applying."""
    import inspect

    from api.batch_jobs.batch_job_status import (
        _batch_plan_cache_key,
        fetch_batch_plan_jurisdictions_cached,
    )

    assert "cohort" not in inspect.signature(fetch_batch_plan_jurisdictions_cached).parameters
    assert "#678" in (fetch_batch_plan_jurisdictions_cached.__doc__ or "")
    assert _batch_plan_cache_key(["AL"], round_robin=True) == _batch_plan_cache_key(["AL"], round_robin=True)
