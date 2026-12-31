"""Offline unit tests for scrapers.youtube.continuous (issue #4444)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from loguru import logger

from scrapers.youtube import continuous as c
from scrapers.youtube.vpn_guard import VpnRequiredError


class _FakeClock:
    def __init__(self, start: datetime | None = None) -> None:
        self.now = start or datetime(2026, 12, 18, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


class _FakeAdapter:
    """In-memory adapter recording every call order for offline orchestration tests."""

    def __init__(
        self,
        *,
        channels: list[c.ChannelRef] | None = None,
        states: dict[str, c.ChannelCrawlState] | None = None,
        new_results: dict[str, c.NewCheckResult | Exception] | None = None,
        missing_captions: list[c.VideoCandidate] | None = None,
        caption_outcomes: dict[str, bool | Exception] | None = None,
        history_pages: dict[str, c.HistoryPageResult | Exception] | None = None,
    ) -> None:
        self.channels = list(channels or [])
        self.states = dict(states or {})
        self.new_results = dict(new_results or {})
        self.missing_captions = list(missing_captions or [])
        self.caption_outcomes = dict(caption_outcomes or {})
        self.history_pages = dict(history_pages or {})
        self.events: list[tuple[str, str]] = []
        self.new_check_records: list[dict[str, Any]] = []
        self.history_records: list[dict[str, Any]] = []
        self.waiting_retry = 0
        self.checks: list[list[str]] = []

    def list_channels(self, states=None) -> list[c.ChannelRef]:
        if not states:
            return list(self.channels)
        wanted = {s.upper() for s in states}
        return [ch for ch in self.channels if ch.state_code.upper() in wanted]

    def load_states(self, channel_ids) -> dict[str, c.ChannelCrawlState]:
        return {cid: self.states[cid] for cid in channel_ids if cid in self.states}

    def check_channel_new_videos(self, channel: c.ChannelRef, state) -> c.NewCheckResult:
        self.events.append(("new_check", channel.channel_id))
        res = self.new_results.get(channel.channel_id, c.NewCheckResult())
        if isinstance(res, Exception):
            raise res
        return res

    def record_new_check(
        self,
        channel_id: str,
        *,
        checked_at: datetime,
        newest_listed_at: datetime | None,
        oldest_listed_at: datetime | None,
    ) -> None:
        self.new_check_records.append(
            {
                "channel_id": channel_id,
                "checked_at": checked_at,
                "newest_listed_at": newest_listed_at,
                "oldest_listed_at": oldest_listed_at,
            }
        )

    def fetch_caption(self, video: c.VideoCandidate) -> bool:
        self.events.append(("caption", video.video_id))
        outcome = self.caption_outcomes.get(video.video_id, True)
        if isinstance(outcome, Exception):
            raise outcome
        return bool(outcome)

    def list_missing_captions(self, states=None, *, exclude_video_ids=None) -> list[c.VideoCandidate]:
        excluded = exclude_video_ids or set()
        out = [v for v in self.missing_captions if v.video_id not in excluded]
        if states:
            wanted = {s.upper() for s in states}
            out = [v for v in out if v.state_code.upper() in wanted]
        return out

    def list_history_page(self, channel: c.ChannelRef, state) -> c.HistoryPageResult:
        self.events.append(("history_page", channel.channel_id))
        res = self.history_pages.get(channel.channel_id, c.HistoryPageResult(history_done=True))
        if isinstance(res, Exception):
            raise res
        return res

    def record_history_page(
        self,
        channel_id: str,
        *,
        oldest_listed_at: datetime | None,
        next_page_token: str | None,
        history_done: bool,
        updated_at: datetime,
    ) -> None:
        self.history_records.append(
            {
                "channel_id": channel_id,
                "oldest_listed_at": oldest_listed_at,
                "next_page_token": next_page_token,
                "history_done": history_done,
                "updated_at": updated_at,
            }
        )

    def check_videos(self, videos) -> list[c.VideoCandidate]:
        self.checks.append([v.video_id for v in videos])
        return list(videos)

    def count_waiting_retry(self, states=None) -> int:
        return self.waiting_retry

    def count_history_left(self, states=None) -> int:
        return len(self.list_missing_captions(states))

    def count_history_channels_left(self, states=None) -> int:
        return sum(
            1
            for ch in self.list_channels(states)
            if not (ch.channel_id in self.states and self.states[ch.channel_id].history_done)
        )


def _ch(cid: str, state: str = "AL") -> c.ChannelRef:
    return c.ChannelRef(channel_id=cid, jurisdiction_id=f"j_{cid}", state_code=state)


def _vid(vid: str, cid: str, title: str, published: str, state: str = "AL") -> c.VideoCandidate:
    return c.VideoCandidate(video_id=vid, channel_id=cid, title=title, published_at=published, state_code=state)


class _FakeHttpError(Exception):
    def __init__(self, status: int, msg: str = "error") -> None:
        super().__init__(msg)
        self.resp = type("Resp", (), {"status": status})()


class _FakeCursor:
    def __init__(self, rows: list[Any] | None = None, fetchone_val: Any = None) -> None:
        self.executed: list[tuple[str, Any]] = []
        self._rows = list(rows or [])
        self._fetchone = fetchone_val
        self.closed = False

    def execute(self, sql: str, params: Any = None) -> None:
        self.executed.append((sql, params))

    def fetchall(self) -> list[Any]:
        return list(self._rows)

    def fetchone(self) -> Any:
        return self._fetchone

    def close(self) -> None:
        self.closed = True


class _FakeConn:
    def __init__(self, cursor: _FakeCursor | None = None) -> None:
        self.cur = cursor or _FakeCursor()
        self.commits = 0
        self.rollbacks = 0

    def cursor(self) -> _FakeCursor:
        return self.cur

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1


def test_order_of_work_and_summary_logging() -> None:
    clock = _FakeClock()
    sleeps: list[float] = []
    vpn_calls = 0

    def fake_vpn() -> None:
        nonlocal vpn_calls
        vpn_calls += 1

    new_v1 = _vid("new1", "UC1", "City Council 2026-12-18", "2026-12-18T10:00:00Z")
    new_v2 = _vid("new2", "UC2", "Planning Commission 2026-12-18", "2026-12-18T11:00:00Z")
    hist_old_promo = _vid("h_promo", "UC1", "Summer Festival Promo", "2026-12-01T00:00:00Z")
    hist_2025_mtg = _vid("h_2025", "UC1", "City Council Meeting", "2025-11-01T00:00:00Z")
    hist_2026_mtg = _vid("h_2026", "UC2", "School Board Meeting", "2026-01-15T00:00:00Z")

    adapter = _FakeAdapter(
        channels=[_ch("UC1"), _ch("UC2")],
        states={
            "UC1": c.ChannelCrawlState(channel_id="UC1", history_page_token="tok_uc1", history_done=False),
            "UC2": c.ChannelCrawlState(channel_id="UC2", history_done=True),
        },
        new_results={
            "UC1": c.NewCheckResult(
                new_videos=[new_v1],
                newest_listed_at=datetime(2026, 12, 18, 10, 0, tzinfo=UTC),
                oldest_listed_at=datetime(2026, 12, 1, 0, 0, tzinfo=UTC),
                api_units_used=2,
            ),
            "UC2": c.NewCheckResult(
                new_videos=[new_v2],
                newest_listed_at=datetime(2026, 12, 18, 11, 0, tzinfo=UTC),
                oldest_listed_at=datetime(2026, 11, 1, 0, 0, tzinfo=UTC),
                api_units_used=2,
            ),
        },
        missing_captions=[hist_old_promo, hist_2025_mtg, hist_2026_mtg, new_v1],
        history_pages={
            "UC1": c.HistoryPageResult(
                videos_listed=50,
                oldest_listed_at=datetime(2024, 5, 1, 0, 0, tzinfo=UTC),
                next_page_token=None,
                history_done=True,
                api_units_used=2,
            )
        },
    )

    lines: list[str] = []
    sink_id = logger.add(lambda msg: lines.append(str(msg)), format="{message}")
    try:
        stats = c.run_pass(
            adapter,
            pass_hours=6,
            caption_delay_seconds=10,
            history_api_budget=10,
            vpn_guard=fake_vpn,
            clock=clock,
            sleep=sleeps.append,
        )
    finally:
        logger.remove(sink_id)

    assert adapter.events == [
        ("new_check", "UC1"),
        ("new_check", "UC2"),
        ("caption", "new2"),
        ("caption", "new1"),
        ("caption", "h_2026"),
        ("caption", "h_2025"),
        ("caption", "h_promo"),
        ("history_page", "UC1"),
    ]
    assert adapter.checks == [["h_promo"]]  # published lately with no length (#5677)
    assert vpn_calls == len(adapter.events) + len(adapter.checks)
    assert stats.channels_checked == 2
    assert stats.new_videos == 2
    assert stats.new_captions_fetched == 2
    assert stats.history_captions_fetched == 3
    assert stats.captions_fetched == 5
    assert stats.history_pages_listed == 1
    assert stats.history_videos_listed == 50
    assert stats.history_channels_done == 1
    assert stats.api_units_used == 7
    assert stats.blocks == 0
    assert not stats.paused_for_block
    assert len(adapter.history_records) == 1
    assert adapter.history_records[0]["history_done"] is True
    assert adapter.history_records[0]["next_page_token"] is None

    summary_lines = [ln.strip() for ln in lines if "pass_summary=" in ln]
    assert len(summary_lines) == 1
    payload = json.loads(summary_lines[0].split("pass_summary=", 1)[1])
    for key in (
        "channels_checked",
        "new_videos",
        "captions_fetched",
        "blocks",
        "history_left",
        "projected_days_left",
    ):
        assert key in payload
    assert payload["channels_checked"] == 2
    assert payload["captions_fetched"] == 5


def test_history_sort_meeting_titles_then_newest_year_first() -> None:
    videos = [
        _vid("promo_2026", "UC1", "Welcome to our city", "2026-12-01T00:00:00Z"),
        _vid("promo_2024", "UC1", "Parade Highlights", "2024-07-04T00:00:00Z"),
        _vid("mtg_2024", "UC1", "City Council Regular Meeting", "2024-08-10T00:00:00Z"),
        _vid("mtg_2026_jan", "UC1", "Public Hearing on Zoning", "2026-01-12T00:00:00Z"),
        _vid("mtg_2025", "UC1", "Planning Commission", "2025-11-20T00:00:00Z"),
        _vid("mtg_2026_dec", "UC1", "School Board Work Session", "2026-12-02T00:00:00Z"),
        _vid("mtg_nodate", "UC1", "Town Hall Forum", None),
    ]
    ordered = [v.video_id for v in c.sort_history_videos(videos)]
    assert ordered == [
        "mtg_2026_dec",
        "mtg_2026_jan",
        "mtg_2025",
        "mtg_2024",
        "mtg_nodate",
        "promo_2026",
        "promo_2024",
    ]


@pytest.mark.parametrize(
    ("phase", "exc"),
    [
        ("new_check", _FakeHttpError(403, "Forbidden")),
        ("new_caption", _FakeHttpError(429, "Too Many Requests")),
        ("history_caption", c.BlockError("IpBlocked", status_code=429)),
        ("history_page", RuntimeError("RequestBlocked: 403")),
    ],
)
def test_stop_rule_backs_off_once_and_pauses_until_next_pass(phase: str, exc: Exception) -> None:
    clock = _FakeClock()
    sleeps: list[float] = []
    v_new = _vid("n1", "UC1", "City Council 2026", "2026-12-18T09:00:00Z")
    v_h1 = _vid("h1", "UC1", "City Council 2025", "2025-12-01T00:00:00Z")
    v_h2 = _vid("h2", "UC2", "City Council 2024", "2024-12-01T00:00:00Z")

    new_results: dict[str, c.NewCheckResult | Exception] = {
        "UC1": exc if phase == "new_check" else c.NewCheckResult(new_videos=[v_new]),
        "UC2": c.NewCheckResult(),
    }
    caption_outcomes: dict[str, bool | Exception] = {
        "n1": exc if phase == "new_caption" else True,
        "h1": exc if phase == "history_caption" else True,
        "h2": True,
    }
    history_pages: dict[str, c.HistoryPageResult | Exception] = {
        "UC1": exc if phase == "history_page" else c.HistoryPageResult(next_page_token="p2"),
        "UC2": c.HistoryPageResult(history_done=True),
    }
    adapter = _FakeAdapter(
        channels=[_ch("UC1"), _ch("UC2")],
        new_results=new_results,
        missing_captions=[v_h1, v_h2],
        caption_outcomes=caption_outcomes,
        history_pages=history_pages,
    )

    stats = c.run_pass(
        adapter,
        pass_hours=6,
        caption_delay_seconds=0,
        backoff_seconds=300,
        history_api_budget=10,
        vpn_guard=lambda: None,
        clock=clock,
        sleep=sleeps.append,
    )

    assert stats.blocks == 1
    assert stats.paused_for_block is True
    assert stats.paused_until == clock.now + timedelta(hours=6)
    assert sleeps == [300]

    # Never retried the blocked target or proceeded to later phases.
    if phase == "new_check":
        assert adapter.events == [("new_check", "UC1")]
    elif phase == "new_caption":
        assert adapter.events == [("new_check", "UC1"), ("new_check", "UC2"), ("caption", "n1")]
    elif phase == "history_caption":
        assert adapter.events == [
            ("new_check", "UC1"),
            ("new_check", "UC2"),
            ("caption", "n1"),
            ("caption", "h1"),
        ]
    elif phase == "history_page":
        assert adapter.events == [
            ("new_check", "UC1"),
            ("new_check", "UC2"),
            ("caption", "n1"),
            ("caption", "h1"),
            ("caption", "h2"),
            ("history_page", "UC1"),
        ]


def test_is_block_error_precision() -> None:
    assert c.is_block_error(_FakeHttpError(403))
    assert c.is_block_error(_FakeHttpError(429))
    assert c.is_block_error(RuntimeError("HTTP 429 Too Many Requests"))
    assert c.is_block_error(type("IpBlocked", (Exception,), {})("blocked"))
    assert c.is_block_error(type("RequestBlocked", (Exception,), {})("blocked"))
    assert not c.is_block_error(RuntimeError("NoTranscriptFound for video abc403xyz"))
    assert not c.is_block_error(RuntimeError("VideoUnavailable id=vid429000"))


def test_vpn_required_error_propagates_and_waits_in_loop() -> None:
    attempts = 0
    waited = 0

    def flaky_vpn() -> None:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise VpnRequiredError("Surfshark is off")

    def fake_wait() -> None:
        nonlocal waited
        waited += 1

    adapter = _FakeAdapter(channels=[_ch("UC1")])
    stop = threading.Event()

    def clock() -> datetime:
        if adapter.events:
            stop.set()
        return datetime(2026, 12, 18, 12, 0, tzinfo=UTC)

    with pytest.raises(VpnRequiredError):
        c.run_pass(adapter, vpn_guard=flaky_vpn, clock=clock)

    attempts = 0
    results = c.run_loop(
        adapter,
        once=False,
        vpn_guard=flaky_vpn,
        wait_for_vpn=fake_wait,
        clock=clock,
        sleep=lambda _s: None,
        stop_event=stop,
    )
    assert waited == 1
    assert len(results) == 1
    assert results[0].channels_checked == 1


def test_history_respects_pass_deadline_and_api_budget() -> None:
    clock = _FakeClock()

    def advancing_sleep(seconds: float) -> None:
        clock.advance(seconds)

    adapter = _FakeAdapter(
        channels=[_ch("UC1"), _ch("UC2"), _ch("UC3")],
        missing_captions=[
            _vid("h1", "UC1", "City Council 1", "2026-12-01T00:00:00Z"),
            _vid("h2", "UC1", "City Council 2", "2026-11-01T00:00:00Z"),
            _vid("h3", "UC1", "City Council 3", "2026-10-01T00:00:00Z"),
        ],
        history_pages={
            "UC1": c.HistoryPageResult(videos_listed=50, next_page_token="p2", api_units_used=2),
            "UC2": c.HistoryPageResult(videos_listed=50, next_page_token="p2", api_units_used=2),
            "UC3": c.HistoryPageResult(videos_listed=50, next_page_token="p2", api_units_used=2),
        },
    )

    stats = c.run_pass(
        adapter,
        pass_hours=1,
        caption_delay_seconds=3600,  # pushes clock straight to deadline after h1
        history_api_budget=10,
        vpn_guard=lambda: None,
        clock=clock,
        sleep=advancing_sleep,
    )
    assert stats.history_captions_fetched == 1
    assert stats.history_pages_listed == 0

    # Reset clock and test spare API budget cap.
    clock2 = _FakeClock()
    stats2 = c.run_pass(
        adapter,
        pass_hours=6,
        caption_delay_seconds=0,
        history_api_budget=2,
        vpn_guard=lambda: None,
        clock=clock2,
        sleep=lambda _s: None,
    )
    assert stats2.history_pages_listed == 1
    assert stats2.api_units_used == 6  # 3 new checks (1 each), 1 recording check (1), 1 history page (2)


def test_dry_run_makes_no_youtube_or_write_calls() -> None:
    adapter = _FakeAdapter(
        channels=[_ch("UC1"), _ch("UC2")],
        missing_captions=[_vid("h1", "UC1", "City Council 2026", "2026-12-01T00:00:00Z")],
    )
    stats = c.run_pass(
        adapter,
        dry_run=True,
        vpn_guard=lambda: (_ for _ in ()).throw(AssertionError("vpn_guard must not run in dry-run")),
        clock=_FakeClock(),
    )
    assert stats.dry_run is True
    assert adapter.events == []
    assert adapter.new_check_records == []
    assert adapter.history_records == []
    assert stats.history_left == 1
    assert stats.history_channels_left == 2
    assert stats.projected_days_left is not None


def test_youtube_lock_contention_and_release(tmp_path: Path) -> None:
    lock_file = tmp_path / "nested" / "youtube.lock"
    with c.youtube_lock(lock_file) as acquired:
        assert acquired == lock_file
        holder = json.loads(lock_file.read_text())
        assert holder["pid"] == os.getpid()
        with pytest.raises(c.LockHeldError, match=str(os.getpid())):
            with c.youtube_lock(lock_file, wait_seconds=0):
                pass
    # File is preserved (never unlinked), and lock is reusable immediately.
    assert lock_file.exists()
    with c.youtube_lock(lock_file):
        pass


def test_cli_returns_lock_exit_code_when_held(tmp_path: Path) -> None:
    lock_file = tmp_path / "youtube.lock"
    with c.youtube_lock(lock_file):
        rc = c.main(["--once", "--dry-run", "--lock-path", str(lock_file)])
    assert rc == c.LOCK_EXIT_CODE


def test_crawl_state_ddl_and_sql_updates(monkeypatch: pytest.MonkeyPatch) -> None:
    # Contract columns check
    for col in (
        "channel_id TEXT PRIMARY KEY",
        "last_new_check_at TIMESTAMPTZ",
        "newest_listed_at TIMESTAMPTZ",
        "oldest_listed_at TIMESTAMPTZ",
        "history_page_token TEXT",
        "history_done BOOLEAN",
        "updated_at TIMESTAMPTZ",
    ):
        assert col in c.CREATE_CRAWL_STATE_TABLE_SQL

    # ensure_crawl_state_table skips DDL when table already exists
    conn_exists = _FakeConn()
    import scrapers.youtube.schema_guard as sg

    monkeypatch.setattr(sg, "is_base_table", lambda conn, rel: True)
    c.ensure_crawl_state_table(conn_exists)
    assert conn_exists.cur.executed == []
    assert conn_exists.commits == 1

    # ensure_crawl_state_table creates schema + table with lock_timeout when missing
    conn_missing = _FakeConn()
    monkeypatch.setattr(sg, "is_base_table", lambda conn, rel: False)
    c.ensure_crawl_state_table(conn_missing)
    sql_joined = "\n".join(s for s, _ in conn_missing.cur.executed)
    assert "lock_timeout" in sql_joined
    assert "CREATE SCHEMA IF NOT EXISTS bronze;" in sql_joined
    assert "bronze.bronze_youtube_channel_crawl" in sql_joined
    assert conn_missing.commits == 1

    # record_new_check uses GREATEST / LEAST upsert and commits
    conn_upd = _FakeConn()
    now = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
    c.record_new_check(
        conn_upd,
        "UC123",
        checked_at=now,
        newest_listed_at=now,
        oldest_listed_at=now - timedelta(days=30),
    )
    sql, params = conn_upd.cur.executed[0]
    assert "GREATEST(" in sql
    assert "LEAST(" in sql
    assert params["channel_id"] == "UC123"
    assert params["last_new_check_at"] == now
    assert conn_upd.commits == 1

    # record_history_page persists token / done flag and commits
    conn_hist = _FakeConn()
    c.record_history_page(
        conn_hist,
        "UC123",
        oldest_listed_at=now - timedelta(days=365),
        next_page_token="NEXT",
        history_done=True,
        updated_at=now,
    )
    hsql, hparams = conn_hist.cur.executed[0]
    assert "CASE WHEN EXCLUDED.history_done THEN NULL ELSE EXCLUDED.history_page_token END" in hsql
    assert hparams["history_done"] is True
    assert conn_hist.commits == 1

    # load_crawl_states supports tuple rows
    cur = _FakeCursor(rows=[("UC123", now, now, now, "tok", False, now)])
    loaded = c.load_crawl_states(_FakeConn(cur), ["UC123"])
    assert loaded["UC123"].history_page_token == "tok"
    assert loaded["UC123"].history_done is False


def test_project_days_left() -> None:
    assert c.project_days_left(0, captions_fetched=10, elapsed_seconds=60) == 0.0
    # 100 captions/hr -> 2,400/day -> 130,297 ≈ 54.3 days
    assert c.project_days_left(130_297, captions_fetched=0, elapsed_seconds=0) == 54.3
    # Measured 200 captions in 1 hour -> 4,800/day -> 24,000 = 5.0 days
    assert c.project_days_left(24_000, captions_fetched=200, elapsed_seconds=3600) == 5.0


def test_systemd_unit_template_and_cli_help() -> None:
    unit = Path(__file__).resolve().parents[1] / "deploy" / "youtube-continuous.service"
    text = unit.read_text()
    assert "Type=simple" in text
    assert "Restart=on-failure" in text
    assert "Nice=10" in text
    assert "scrapers.youtube.continuous" in text

    import os

    src = str(Path(__file__).resolve().parents[1] / "src")
    env = dict(os.environ)
    env["PYTHONPATH"] = f"{src}{os.pathsep}{env['PYTHONPATH']}" if env.get("PYTHONPATH") else src
    proc = subprocess.run(
        [sys.executable, "-m", "scrapers.youtube.continuous", "--help"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    for flag in ("--once", "--pass-hours", "--states", "--dry-run", "--lock-path"):
        assert flag in proc.stdout


def test_new_captions_stop_when_the_next_pass_is_due() -> None:
    """A catch-up lists more videos than one pass can caption: meetings go first and the pass still ends."""
    clock = _FakeClock()
    videos = [c.VideoCandidate(video_id="parade", channel_id="UC1", title="Holiday Parade")] + [
        c.VideoCandidate(video_id=f"m{i}", channel_id="UC1", title=f"City Council Meeting {i}") for i in range(500)
    ]
    channel = c.ChannelRef(
        channel_id="UC1", jurisdiction_id="a_1", jurisdiction_name="A", jurisdiction_type="city", state_code="AL"
    )
    adapter = _FakeAdapter(channels=[channel], new_results={"UC1": c.NewCheckResult(new_videos=videos)})
    stats = c.run_pass(
        adapter,
        pass_hours=1,
        caption_delay_seconds=60,
        history_api_budget=0,
        max_history_captions=0,
        vpn_guard=lambda: None,
        clock=clock,
        sleep=clock.advance,
    )
    fetched = [vid for kind, vid in adapter.events if kind == "caption"]
    assert stats.new_videos == 501
    assert 0 < len(fetched) <= 61
    assert "parade" not in fetched


def test_daily_timer_runs_one_bounded_pass() -> None:
    units = Path(__file__).resolve().parents[1] / "systemd"
    service = (units / "youtube-new-videos.service").read_text(encoding="utf-8")
    assert "scrapers.youtube.continuous --once" in service
    assert "--pass-hours 22" in service
    assert "--history-api-budget 0" in service
    assert "--max-history-captions 0" not in service
    assert "--no-wait-vpn" not in service
    assert "TimeoutStartSec=23h" in service
    assert "OnCalendar=*-*-* 02:15:00 America/Chicago" in (units / "youtube-new-videos.timer").read_text(encoding="utf-8")


def _first_check(known: set[str], ages: list[int], next_page: str | None = "P2") -> tuple[Any, list[str]]:
    """``check_channel_new_videos`` over a first page whose uploads are ``ages`` days old."""
    kept: list[str] = []
    adapter = object.__new__(c.PostgresYouTubeAdapter)
    adapter._known_video_ids = lambda channel_id: known
    now = datetime.now(UTC)
    items = [
        {"snippet": {"resourceId": {"videoId": f"v{d}"}, "publishedAt": (now - timedelta(days=d)).isoformat()}}
        for d in ages
    ]
    adapter._api_get = lambda path, params: ({"items": items, **({"nextPageToken": next_page} if next_page else {})}, 1)

    def upsert(channel: Any, new_items: list[dict[str, Any]]) -> tuple[list[Any], int]:
        kept.extend(i["video_id"] for i in new_items)
        return [], 0

    adapter._enrich_and_upsert = upsert
    channel = c.ChannelRef(channel_id="UCnew", jurisdiction_id="arlington_0102956", state_code="AL")
    return adapter.check_channel_new_videos(channel, None), kept


def test_first_check_of_a_channel_with_nothing_stored_keeps_only_recent_uploads() -> None:
    """#5659: thousands of cataloged channels join the pass; their old videos must not flood the caption queue."""
    result, kept = _first_check(set(), [3, 44, 46, 900])
    assert kept == ["v3", "v44"]
    # The older uploads aren't lost: history hasn't started, so it begins at the first page.
    assert result.initial_history_page_token is None
    assert result.history_exhausted is False


def test_a_channel_with_stored_videos_keeps_everything_newer_than_what_we_hold() -> None:
    _, kept = _first_check({"v900"}, [3, 46, 900])
    assert kept == ["v3", "v46"]


def test_first_check_with_only_recent_uploads_moves_on_to_the_next_page() -> None:
    result, kept = _first_check(set(), [1, 2])
    assert kept == ["v1", "v2"]
    assert result.initial_history_page_token == "P2"


def test_cataloged_channels_only_add_to_the_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    """#5659: a channel the registry already ties to a place keeps that place."""
    from scrapers.youtube import catalog_channels as cc

    def place(jid: str, *channels: str) -> dict[str, Any]:
        return {"jurisdiction_id": jid, "state_code": "AL", "youtube_channels": [{"channel_id": ch} for ch in channels]}

    monkeypatch.setattr(cc, "excluded_channel_ids", lambda cur: ["UCexcluded"])
    monkeypatch.setattr(cc, "registry_channel_rows", lambda cur, **_: [place("a_town", "UC1"), place("b_town", "UC1")])
    monkeypatch.setattr(cc, "stored_channel_rows", lambda cur, **_: [])
    monkeypatch.setattr(
        cc, "catalog_only_channel_rows", lambda cur, **_: [place("b_town", "UC1", "UC2", "UC3", "UCexcluded")]
    )

    class Conn:
        def cursor(self, **_: Any) -> Any:
            return type("Cur", (), {"close": lambda self: None})()

    adapter = object.__new__(c.PostgresYouTubeAdapter)
    adapter.conn = Conn()
    assert [(ch.channel_id, ch.jurisdiction_id) for ch in adapter.list_channels(None)] == [
        ("UC1", "a_town"),
        ("UC2", "b_town"),
        ("UC3", "b_town"),
    ]


def test_with_reconnect_recovers_from_closed_and_dropped_connections() -> None:
    """#5895: Postgres dropped overnight and every caption fetch failed for an hour before crashing."""
    import psycopg2

    class FakeConn:
        def __init__(self, *, closed: int = 0) -> None:
            self.closed = closed
            self.close_calls = 0

        def close(self) -> None:
            self.close_calls += 1
            self.closed = 1

    created: list[FakeConn] = []

    def fake_connect(url: str) -> FakeConn:
        conn = FakeConn(closed=0)
        created.append(conn)
        return conn

    adapter = object.__new__(c.PostgresYouTubeAdapter)
    adapter.database_url = "postgresql://test/db"
    adapter._connect = fake_connect
    adapter.conn = FakeConn(closed=1)

    # Case 1: already closed before the call -> reconnects before invoking fn once.
    calls: list[FakeConn] = []
    result = adapter._with_reconnect(lambda: (calls.append(adapter.conn), "ok")[1])
    assert result == "ok"
    assert len(created) == 1
    assert calls == [created[0]]

    # Case 2: SSL drop mid-call -> reconnects and retries once.
    attempts = 0

    def flaky() -> str:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise psycopg2.OperationalError("SSL connection has been closed unexpectedly")
        return "recovered"

    assert adapter._with_reconnect(flaky) == "recovered"
    assert attempts == 2
    assert len(created) == 2
    assert created[0].close_calls == 1

    # Case 3: non-connection errors propagate without reconnecting.
    with pytest.raises(c.BlockError):
        adapter._with_reconnect(lambda: (_ for _ in ()).throw(c.BlockError("429", status_code=429)))
    with pytest.raises(VpnRequiredError):
        adapter._with_reconnect(lambda: (_ for _ in ()).throw(VpnRequiredError("vpn down")))
    assert len(created) == 2


def test_fetch_caption_and_enrich_do_not_repeat_youtube_calls_on_db_reconnect(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """#5895: when only the DB write drops, reconnect and retry the write without re-fetching from YouTube."""
    import psycopg2
    from scrapers.youtube import backfill_channel_from_api as bc
    from scrapers.youtube import backfill_jurisdiction_transcripts as bjt

    class FakeConn:
        def __init__(self) -> None:
            self.closed = 0

        def close(self) -> None:
            self.closed = 1

    conns: list[FakeConn] = []

    def fake_connect(url: str) -> FakeConn:
        conn = FakeConn()
        conns.append(conn)
        return conn

    adapter = object.__new__(c.PostgresYouTubeAdapter)
    adapter.database_url = "postgresql://test/db"
    adapter._connect = fake_connect
    adapter.conn = FakeConn()

    # fetch_caption: caption API called once; upsert retries after InterfaceError.
    caption_fetches = 0
    upserts = 0

    class FakeLoader:
        last_caption_error = None

        def fetch_transcript(self, video_id: str) -> dict[str, Any]:
            nonlocal caption_fetches
            caption_fetches += 1
            return {"raw_text": "hello meeting"}

    def fake_upsert_transcript(conn: Any, video_id: str, yt: Any) -> None:
        nonlocal upserts
        upserts += 1
        if upserts == 1:
            raise psycopg2.InterfaceError("connection already closed")

    adapter._loader = FakeLoader()
    monkeypatch.setattr(bjt, "upsert_bronze_transcript", fake_upsert_transcript)
    video = c.VideoCandidate(video_id="vid1", channel_id="UC1")
    assert adapter.fetch_caption(video) is True
    assert caption_fetches == 1
    assert upserts == 2
    assert len(conns) == 1

    # _enrich_and_upsert: videos API called once; upsert_rows retries after InterfaceError.
    api_calls = 0
    row_upserts = 0

    def fake_api_get(path: str, params: dict[str, str]) -> tuple[dict[str, Any], int]:
        nonlocal api_calls
        api_calls += 1
        return {"items": [{"id": "vid1", "snippet": {"title": "Council"}, "contentDetails": {"duration": "PT5M"}}]}, 1

    def fake_upsert_rows(conn: Any, rows: list[dict[str, Any]], **_: Any) -> None:
        nonlocal row_upserts
        row_upserts += 1
        if row_upserts == 1:
            raise psycopg2.InterfaceError("connection already closed")

    adapter._api_get = fake_api_get
    monkeypatch.setattr(bc, "upsert_rows", fake_upsert_rows)
    channel = c.ChannelRef(channel_id="UC1", state_code="AL")
    cands, units = adapter._enrich_and_upsert(channel, [{"video_id": "vid1", "title": "Council"}])
    assert len(cands) == 1
    assert units == 1
    assert api_calls == 1
    assert row_upserts == 2
    assert len(conns) == 2


def test_list_missing_captions_reconnects_after_interface_error() -> None:
    """#5895: reproduces the exact 2026-12-31 07:25 crash in list_missing_captions."""
    import psycopg2

    class DeadConn:
        closed = 0

        def cursor(self, **_: Any) -> Any:
            raise psycopg2.InterfaceError("connection already closed")

        def close(self) -> None:
            self.closed = 1

    class GoodCursor:
        def execute(self, sql: str, params: Any) -> None:
            pass

        def fetchall(self) -> list[dict[str, Any]]:
            return [{"video_id": "v1", "channel_id": "UC1", "title": "Meeting", "state_code": "AL"}]

        def close(self) -> None:
            pass

    class GoodConn:
        closed = 0

        def cursor(self, **_: Any) -> GoodCursor:
            return GoodCursor()

        def close(self) -> None:
            self.closed = 1

    adapter = object.__new__(c.PostgresYouTubeAdapter)
    adapter.database_url = "postgresql://test/db"
    adapter._connect = lambda url: GoodConn()
    adapter.conn = DeadConn()

    rows = adapter.list_missing_captions(None)
    assert [r.video_id for r in rows] == ["v1"]
    assert isinstance(adapter.conn, GoodConn)
