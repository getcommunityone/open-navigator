"""Don't spend caption requests on videos that can't answer yet (issue #5677). Offline: no database, no YouTube."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from typing import Any

import pytest
import requests
from loguru import logger
from scrapers.youtube import continuous as c
from test_youtube_continuous_4444 import (
    _ch,
    _FakeAdapter,
    _FakeClock,
    _FakeConn,
    _FakeCursor,
    _vid,
)
from youtube_transcript_api import _errors as yt_errors

NOT_STARTED = "This live event will begin in 4 days."


class _DictConn(_FakeConn):
    def cursor(self, **_: Any) -> _FakeCursor:
        return self.cur


class _RealCaptions(_FakeAdapter):
    """The pass with the fake's listings and the real adapter's caption fetch."""

    def __init__(self, real: c.PostgresYouTubeAdapter, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.real = real

    def fetch_caption(self, video: c.VideoCandidate) -> bool:
        self.events.append(("caption", video.video_id))
        return self.real.fetch_caption(video)

    def check_videos(self, videos: list[c.VideoCandidate]) -> list[c.VideoCandidate]:
        self.checks.append([v.video_id for v in videos])
        return self.real.check_videos(videos)


def _dated(vid: str, event_date: str, *, minutes: int | None = None, published: str | None = None) -> c.VideoCandidate:
    return c.VideoCandidate(
        video_id=vid,
        channel_id="UC1",
        title="City Council",
        event_date=event_date,
        published_at=published,
        duration_minutes=minutes,
    )


def _held(vid: str) -> c.VideoCandidate:
    return _dated(vid, "2026-12-01", minutes=60)


def _asked(adapter: _FakeAdapter) -> list[str]:
    return [vid for kind, vid in adapter.events if kind == "caption"]


def _run(adapter: _FakeAdapter, clock: _FakeClock, **kwargs: Any) -> c.PassStats:
    return c.run_pass(
        adapter,
        caption_delay_seconds=kwargs.pop("caption_delay_seconds", 0),
        history_api_budget=0,
        vpn_guard=lambda: None,
        clock=clock,
        sleep=kwargs.pop("sleep", lambda _s: None),
        **kwargs,
    )


def _adapter(monkeypatch: pytest.MonkeyPatch, outcomes: dict[str, Any]) -> tuple[c.PostgresYouTubeAdapter, _DictConn]:
    """The real adapter and loader; only the caption API itself is faked."""
    from scrapers.youtube import load_youtube_events_to_postgres as lm
    from scrapers.youtube import transcript_api_client as tac

    def fake_api(video_id: str, **_: Any) -> Any:
        outcome = outcomes[video_id]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(lm, "require_vpn", lambda: None)
    monkeypatch.setattr(tac, "fetch_transcript_from_api", fake_api)
    loader = object.__new__(lm.YouTubeEventsLoader)
    loader.transcript_source = "auto"
    loader.use_ytdlp_fallback = False
    loader.cookies_file = None
    conn = _DictConn()
    adapter = object.__new__(c.PostgresYouTubeAdapter)
    adapter.conn = conn
    adapter._loader = loader
    return adapter, conn


def _recorded(conn: _DictConn) -> list[tuple[str, str]]:
    return [
        (params[0], params[1])
        for sql, params in conn.cur.executed
        if "INSERT INTO bronze.bronze_transcript_fetch_attempts" in sql
    ]


def test_only_the_meeting_already_held_is_asked_for_until_the_date_passes() -> None:
    clock = _FakeClock()  # 2026-12-18 12:00 UTC
    adapter = _FakeAdapter(missing_captions=[_dated("past", "2026-12-17"), _dated("future", "2026-12-20")])

    stats = _run(adapter, clock)
    assert _asked(adapter) == ["past"]
    assert stats.captions_upcoming == 1
    assert stats.captions_failed == 0

    adapter.events.clear()
    clock.now = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)
    stats = _run(adapter, clock)
    assert sorted(_asked(adapter)) == ["future", "past"]
    assert stats.captions_upcoming == 0


def test_a_bare_date_of_today_in_central_time_waits_for_tomorrow() -> None:
    # 03:00 UTC on the 19th is still the evening of the 18th in US Central.
    clock = _FakeClock(datetime(2026, 12, 19, 3, 0, tzinfo=UTC))
    adapter = _FakeAdapter(missing_captions=[_dated("tonight", "2026-12-18"), _dated("yesterday", "2026-12-17")])

    stats = _run(adapter, clock)

    assert _asked(adapter) == ["yesterday"]
    assert stats.captions_upcoming == 1


def test_newly_listed_upcoming_videos_are_not_asked_for_and_count_once() -> None:
    scheduled = c.VideoCandidate(
        video_id="scheduled", channel_id="UC1", published_at="2026-12-10T00:00:00Z", upcoming=True
    )
    later = _vid("later", "UC1", "City Council", "2026-12-19T00:00:00Z")
    held = _vid("held", "UC1", "City Council", "2026-12-18T09:00:00Z")
    adapter = _FakeAdapter(
        channels=[_ch("UC1")],
        new_results={"UC1": c.NewCheckResult(new_videos=[scheduled, later, held])},
        # The history step sees them again as stored rows; the pass must not ask for them or count them twice.
        missing_captions=[_dated("scheduled", "2026-12-10"), _dated("later", "2026-12-19")],
    )

    stats = _run(adapter, _FakeClock())

    assert _asked(adapter) == ["held"]
    assert stats.captions_upcoming == 2


def test_the_listing_marks_what_youtube_calls_upcoming(monkeypatch: pytest.MonkeyPatch) -> None:
    from scrapers.youtube import backfill_channel_from_api as api

    monkeypatch.setattr(api, "upsert_rows", lambda conn, rows, **_: len(rows))
    adapter = object.__new__(c.PostgresYouTubeAdapter)
    adapter.conn = _FakeConn()
    entries = [
        {"id": vid, "snippet": {"title": "City Council", "liveBroadcastContent": state}, "contentDetails": {}}
        for vid, state in (("soon", "upcoming"), ("done", "none"))
    ]
    adapter._api_get = lambda path, params: ({"items": entries}, 1)

    candidates, _ = adapter._enrich_and_upsert(_ch("UC1"), [{"video_id": "soon"}, {"video_id": "done"}])

    assert [(v.video_id, v.upcoming) for v in candidates] == [("soon", True), ("done", False)]


@pytest.mark.parametrize("reason", [NOT_STARTED, "Premieres in 5 hours", "Premiere will begin shortly"])
def test_a_stream_that_has_not_begun_is_upcoming_not_failed(monkeypatch: pytest.MonkeyPatch, reason: str) -> None:
    real, conn = _adapter(
        monkeypatch,
        {
            "soon": yt_errors.VideoUnplayable("soon", reason, []),
            "also": yt_errors.VideoUnplayable("also", reason, []),
        },
    )
    adapter = _RealCaptions(real, missing_captions=[_dated("soon", "2026-12-01"), _dated("also", "2026-12-01")])
    sleeps: list[float] = []

    stats = _run(adapter, _FakeClock(), caption_delay_seconds=25, sleep=sleeps.append)

    assert stats.captions_upcoming == 2
    assert stats.captions_failed == 0
    assert _recorded(conn) == []
    assert sleeps == [25]  # it was still a request, so the next one waits


@pytest.mark.parametrize(
    "answer",
    [
        yt_errors.TranscriptsDisabled("v1"),
        yt_errors.NoTranscriptFound("v1", ["en"], ""),
        yt_errors.VideoUnavailable("v1"),
        {"video_id": "v1", "raw_text": "  ", "segments": []},
    ],
    ids=["disabled", "none-found", "unavailable", "empty"],
)
def test_a_clean_no_captions_answer_is_recorded_once(monkeypatch: pytest.MonkeyPatch, answer: Any) -> None:
    real, conn = _adapter(monkeypatch, {"v1": answer})

    assert real.fetch_caption(_held("v1")) is False

    assert _recorded(conn) == [("v1", "no_captions")]


@pytest.mark.parametrize(
    "error",
    [
        requests.exceptions.ConnectionError("Connection reset by peer"),
        requests.exceptions.ReadTimeout("Read timed out."),
        requests.exceptions.ChunkedEncodingError("Connection broken"),
        yt_errors.YouTubeRequestFailed("v1", requests.exceptions.HTTPError("500 Server Error: Internal Server Error")),
        yt_errors.AgeRestricted("v1"),
        yt_errors.VideoUnplayable("v1", "Join this channel to get access", []),
        RuntimeError("something new"),
    ],
    ids=lambda e: type(e).__name__,
)
def test_an_unclear_failure_is_not_recorded(monkeypatch: pytest.MonkeyPatch, error: Exception) -> None:
    real, conn = _adapter(monkeypatch, {"v1": error})

    assert real.fetch_caption(_held("v1")) is False

    assert _recorded(conn) == []


@pytest.mark.parametrize(
    "error",
    [
        yt_errors.IpBlocked("v1"),
        yt_errors.RequestBlocked("v1"),
        yt_errors.YouTubeRequestFailed("v1", requests.exceptions.HTTPError("403 Client Error: Forbidden for url: x")),
    ],
    ids=["ip", "request", "403"],
)
def test_a_block_stops_the_run_and_is_not_recorded(monkeypatch: pytest.MonkeyPatch, error: Exception) -> None:
    real, conn = _adapter(monkeypatch, {"v1": error})

    with pytest.raises(c.BlockError):
        real.fetch_caption(_held("v1"))

    assert _recorded(conn) == []


def test_one_videos_answer_does_not_carry_over_to_the_next(monkeypatch: pytest.MonkeyPatch) -> None:
    real, conn = _adapter(
        monkeypatch,
        {"v1": yt_errors.TranscriptsDisabled("v1"), "v2": None},  # v2: no payload and no error, so unsure
    )

    real.fetch_caption(_held("v1"))
    real.fetch_caption(_held("v2"))

    assert _recorded(conn) == [("v1", "no_captions")]


def test_listing_leaves_recorded_videos_out_for_the_retry_window() -> None:
    adapter = object.__new__(c.PostgresYouTubeAdapter)
    adapter.conn = _DictConn()

    adapter.list_missing_captions(["al"], exclude_video_ids={"new1"})

    ((sql, params),) = adapter.conn.cur.executed
    flat = " ".join(sql.split())
    assert "AND NOT EXISTS ( SELECT 1 FROM bronze.bronze_transcript_fetch_attempts a" in flat
    assert "a.video_id = y.video_id" in flat
    assert "a.last_attempt_at > CURRENT_TIMESTAMP - make_interval(days => CASE WHEN" in flat
    assert "GREATEST(y.published_at, y.event_date::timestamp) > CURRENT_TIMESTAMP - make_interval(days => %s)" in flat
    assert "THEN %s ELSE %s END" in flat
    # states, excluded ids, then: posted in the last 14 days, wait 3 days, else 30.
    assert params == [["AL"], ["new1"], 14, 3, 30]
    assert flat.count("%s") == len(params)


def test_waiting_videos_are_counted_but_stay_in_history_left() -> None:
    adapter = object.__new__(c.PostgresYouTubeAdapter)
    adapter.conn = _DictConn(_FakeCursor(fetchone_val=(7,)))

    assert adapter.count_waiting_retry(None) == 7
    assert adapter.count_history_left(None) == 7

    (waiting_sql, waiting_params), (left_sql, _) = adapter.conn.cur.executed
    assert "AND EXISTS (" in " ".join(waiting_sql.split())
    assert "NOT EXISTS ( SELECT 1 FROM bronze.bronze_transcript_fetch_attempts" not in " ".join(waiting_sql.split())
    assert waiting_params == [14, 3, 30]
    # "Listed videos still without captions": waiting ones have none, so the total does not filter them.
    assert "bronze_transcript_fetch_attempts" not in left_sql


def test_the_adapter_creates_the_attempts_table_when_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    import psycopg2
    from scrapers.youtube import schema_guard

    conn = _FakeConn()
    monkeypatch.setattr(psycopg2, "connect", lambda url: conn)
    monkeypatch.setattr(schema_guard, "is_base_table", lambda conn, rel: False)

    c.PostgresYouTubeAdapter("postgresql://unused")

    sql = "\n".join(s for s, _ in conn.cur.executed)
    assert "CREATE TABLE IF NOT EXISTS bronze.bronze_transcript_fetch_attempts" in sql


def test_the_summary_has_both_new_numbers() -> None:
    adapter = _FakeAdapter(missing_captions=[_dated("future", "2026-12-30")])
    adapter.waiting_retry = 4
    lines: list[str] = []
    sink_id = logger.add(lambda msg: lines.append(str(msg)), format="{message}")
    try:
        _run(adapter, _FakeClock())
    finally:
        logger.remove(sink_id)

    summary = next(ln for ln in lines if "pass_summary=" in ln)
    payload = json.loads(summary.split("pass_summary=", 1)[1])
    assert payload["captions_upcoming"] == 1
    assert payload["captions_waiting_retry"] == 4
    done = next(ln for ln in lines if "YouTube pass done" in ln)
    assert "captions_upcoming=1" in done and "captions_waiting_retry=4" in done


ACCOUNT = "This video is no longer available because the YouTube account associated with this video has been "


def _api_answer(vid: str, state: str = "none", duration: str | None = "PT54M10S") -> dict[str, Any]:
    details = {"duration": duration} if duration else {}
    return {"items": [{"id": vid, "snippet": {"liveBroadcastContent": state}, "contentDetails": details}]}


def _recent(vid: str) -> c.VideoCandidate:
    """A stored row published this week with no length: it may not have aired."""
    return _dated(vid, "2026-12-15", published="2026-12-15T18:00:00")


def _saved(conn: _DictConn) -> list[tuple[str, Any]]:
    return [(sql, params) for sql, params in conn.cur.executed if sql.startswith("UPDATE")]


def test_a_recorded_video_is_held_whatever_date_its_title_gave_it() -> None:
    typo = _dated("typo", "2027-12-14", minutes=55, published="2026-12-15T18:00:00")
    today = _dated("today", "2026-12-18", minutes=30)
    unaired = _dated("unaired", "2027-12-14")
    adapter = _FakeAdapter(missing_captions=[typo, today, unaired])

    stats = _run(adapter, _FakeClock())

    assert sorted(_asked(adapter)) == ["today", "typo"]
    assert stats.captions_upcoming == 1


def test_an_evening_upload_is_not_held_back_by_its_utc_date() -> None:
    # 8 p.m. Central on the 18th is the 19th in UTC, which the listing stores as event_date.
    clock = _FakeClock(datetime(2026, 12, 19, 3, 0, tzinfo=UTC))
    adapter = _FakeAdapter(missing_captions=[_dated("evening", "2026-12-19", published="2026-12-19T02:00:00")])

    stats = _run(adapter, clock)

    assert _asked(adapter) == ["evening"]
    assert stats.captions_upcoming == 0


# The id isn't "live": conftest skips anything with that keyword.
@pytest.mark.parametrize("state", ["upcoming", "live"], ids=["upcoming", "on-air"])
def test_a_stored_stream_that_has_not_finished_is_not_asked_for(monkeypatch: pytest.MonkeyPatch, state: str) -> None:
    real, conn = _adapter(monkeypatch, {})
    real._api_get = lambda path, params: (_api_answer("v1", state, "P0D"), 1)
    adapter = _RealCaptions(real, missing_captions=[_recent("v1")])

    stats = _run(adapter, _FakeClock())

    assert _asked(adapter) == []
    assert stats.captions_upcoming == 1
    assert stats.api_units_used == 1
    assert _saved(conn) == [] and _recorded(conn) == []


def test_the_listing_marks_a_live_video_and_carries_its_length(monkeypatch: pytest.MonkeyPatch) -> None:
    from scrapers.youtube import backfill_channel_from_api as api

    monkeypatch.setattr(api, "upsert_rows", lambda conn, rows, **_: len(rows))
    adapter = object.__new__(c.PostgresYouTubeAdapter)
    adapter.conn = _FakeConn()
    entries = _api_answer("now", "live", "P0D")["items"] + _api_answer("done")["items"]
    adapter._api_get = lambda path, params: ({"items": entries}, 1)

    candidates, _ = adapter._enrich_and_upsert(_ch("UC1"), [{"video_id": "now"}, {"video_id": "done"}])

    assert [(v.upcoming, v.duration_minutes) for v in candidates] == [(True, None), (False, 55)]


def test_a_finished_recording_has_its_length_saved_and_its_answer_recorded(monkeypatch: pytest.MonkeyPatch) -> None:
    real, conn = _adapter(monkeypatch, {"v1": yt_errors.TranscriptsDisabled("v1")})
    calls: list[tuple[str, dict[str, str]]] = []

    def api_get(path: str, params: dict[str, str]) -> tuple[dict[str, Any], int]:
        calls.append((path, params))
        return _api_answer("v1"), 1

    real._api_get = api_get

    _run(_RealCaptions(real, missing_captions=[_recent("v1")]), _FakeClock())

    assert calls == [("videos", {"part": "snippet,contentDetails", "id": "v1"})]
    ((sql, params),) = _saved(conn)
    assert " ".join(sql.split()) == (
        "UPDATE bronze.bronze_event_youtube SET duration_minutes = %s "
        "WHERE video_id = %s AND COALESCE(duration_minutes, 0) = 0"
    )
    assert params == (55, "v1")
    assert _recorded(conn) == [("v1", "no_captions")]


@pytest.mark.parametrize(
    "api",
    [
        c.BlockError("All YouTube Data API keys are out of quota", status_code=403),
        OSError("Connection reset"),
        {"items": []},
    ],
    ids=["no-quota", "network", "not-listed"],
)
def test_without_an_answer_the_video_is_asked_and_nothing_is_recorded(
    monkeypatch: pytest.MonkeyPatch, api: Any
) -> None:
    real, conn = _adapter(monkeypatch, {"v1": yt_errors.TranscriptsDisabled("v1")})

    def api_get(path: str, params: dict[str, str]) -> tuple[dict[str, Any], int]:
        if isinstance(api, Exception):
            raise api
        return api, 1

    real._api_get = api_get
    adapter = _RealCaptions(real, missing_captions=[_recent("v1")])

    stats = _run(adapter, _FakeClock())

    assert _asked(adapter) == ["v1"]
    assert stats.blocks == 0
    assert _saved(conn) == [] and _recorded(conn) == []


def test_recordings_are_checked_fifty_at_a_time_and_only_as_the_pass_reaches_them() -> None:
    old = _dated("old", "2026-01-05", published="2026-01-05T18:00:00")
    rows = [_recent(f"v{i:03d}") for i in range(120)] + [_held("long"), old]

    adapter = _FakeAdapter(missing_captions=rows)
    stats = _run(adapter, _FakeClock(), max_history_captions=1)
    assert [len(batch) for batch in adapter.checks] == [50]
    assert stats.api_units_used == 1

    adapter = _FakeAdapter(missing_captions=rows)
    _run(adapter, _FakeClock())
    # Only rows with no length published in the last 60 days are worth a call.
    assert [len(batch) for batch in adapter.checks] == [50, 50, 20]
    assert len(_asked(adapter)) == 122


def test_checks_stop_at_their_cap_and_come_out_of_the_history_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(c, "MAX_CHECK_UNITS_PER_PASS", 2)
    adapter = _FakeAdapter(channels=[_ch("UC1")], missing_captions=[_recent(f"v{i:03d}") for i in range(120)])

    stats = c.run_pass(adapter, caption_delay_seconds=0, history_api_budget=2, vpn_guard=lambda: None,
                       clock=_FakeClock(), sleep=lambda _s: None)  # fmt: skip

    assert len(adapter.checks) == 2
    assert len(_asked(adapter)) == 120
    assert stats.history_pages_listed == 0  # the two units went on checks


@pytest.mark.parametrize("reason", ["This video is private", ACCOUNT + "closed.", ACCOUNT + "terminated."])
def test_a_private_or_closed_account_video_is_recorded(monkeypatch: pytest.MonkeyPatch, reason: str) -> None:
    real, conn = _adapter(monkeypatch, {"v1": yt_errors.VideoUnplayable("v1", reason, [])})

    # The Data API doesn't list such a video, so it has no length.
    assert real.fetch_caption(_recent("v1")) is False

    assert _recorded(conn) == [("v1", "unavailable")]


@pytest.mark.parametrize("reason", ["We're processing this video. Check back later.", "Offline.", None])
def test_a_video_still_processing_or_an_unknown_reason_is_not_recorded(
    monkeypatch: pytest.MonkeyPatch, reason: str | None
) -> None:
    real, conn = _adapter(monkeypatch, {"v1": yt_errors.VideoUnplayable("v1", reason, [])})

    real.fetch_caption(_held("v1"))

    assert _recorded(conn) == []


def test_a_failed_request_stored_by_the_older_backfill_does_not_make_a_video_wait() -> None:
    from scrapers.youtube.transcript_api_client import format_transcript_error

    adapter = object.__new__(c.PostgresYouTubeAdapter)
    adapter.conn = _DictConn()
    adapter.list_missing_captions(None)
    ((sql, _),) = adapter.conn.cur.executed
    assert f"COALESCE(a.last_error, '') !~ '{c.FAILED_REQUEST_ERRORS}'" in " ".join(sql.split())

    failures = [
        requests.exceptions.ChunkedEncodingError("Connection broken: InvalidChunkLength"),
        requests.exceptions.ConnectionError("Max retries exceeded"),
        requests.exceptions.ReadTimeout("Read timed out."),
        yt_errors.YouTubeRequestFailed("v1", requests.exceptions.HTTPError("400 Client Error: Bad Request")),
    ]
    answers = [yt_errors.TranscriptsDisabled("v1"), yt_errors.VideoUnavailable("v1")]
    assert all(re.search(c.FAILED_REQUEST_ERRORS, format_transcript_error(e)) for e in failures)
    assert not any(re.search(c.FAILED_REQUEST_ERRORS, format_transcript_error(e)) for e in answers)
    assert not re.search(c.FAILED_REQUEST_ERRORS, "TranscriptsDisabled")


def test_the_waiting_count_is_there_when_new_videos_fill_the_pass() -> None:
    clock = _FakeClock()
    videos = [_vid(f"n{i}", "UC1", "City Council", "2026-12-18T09:00:00Z") for i in range(5)]
    adapter = _FakeAdapter(channels=[_ch("UC1")], new_results={"UC1": c.NewCheckResult(new_videos=videos)})
    adapter.waiting_retry = 9

    stats = _run(adapter, clock, pass_hours=1, caption_delay_seconds=3600, sleep=clock.advance)

    assert len(_asked(adapter)) == 1
    assert stats.captions_waiting_retry == 9
