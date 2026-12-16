"""#2682: a channel refresh follows the newest stored publish time, not the row's write time."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path

from scrapers.youtube import channel_freshness as fresh
from scrapers.youtube.load_youtube_events_to_postgres import YouTubeEventsLoader

ROOT = Path(__file__).resolve().parents[3]
PRIORITY_SCRIPT = (
    ROOT / "packages/scrapers/scripts/youtube_run_priority_states_last_n.sh"
)

PUBLISHED = datetime(2026, 11, 17, 15, 0, tzinfo=UTC)
LATER_UPLOAD = datetime(2026, 11, 23, 18, 0, tzinfo=UTC)
ROW_WRITTEN = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


class _Conn:
    def __init__(self, value):
        self.sql = ""
        self.params = None
        self.value = value

    def cursor(self):
        conn = self

        class _Cursor:
            def execute(self, sql, params=None):
                conn.sql = sql
                conn.params = params

            def fetchone(self):
                return (conn.value,)

            def close(self):
                return None

        return _Cursor()


def test_refresh_cursor_is_the_newest_publish_time_not_the_write():
    """Tuscaloosa's newest stored upload was 2026-11-17. A 2026-12-01 rewrite of last_updated
    must not become the cursor, or the 2026-11-23 upload is treated as already loaded."""
    loader = YouTubeEventsLoader.__new__(YouTubeEventsLoader)
    loader.conn = _Conn(datetime(2026, 11, 17, 15, 0))  # naive, as bronze may return it
    got = loader.get_most_recent_video_date(
        "tuscaloosa_0177256", "UC74dczS0B3MhDhUHp2ZGRPA"
    )
    assert got == PUBLISHED
    assert "MAX(published_at)" in loader.conn.sql
    assert "MAX(last_updated)" not in loader.conn.sql
    # The page stops once an upload is older than the cursor. Nov 23 is after Nov 17, so it is kept.
    # The old cursor (the Dec 1 write) is after Nov 23, so that upload was skipped.
    assert not (LATER_UPLOAD < got)
    assert LATER_UPLOAD < ROW_WRITTEN


def test_channels_behind_when_rss_is_newer_than_bronze():
    row = fresh.ChannelRow("tuscaloosa_0177256", "UC74", "AL", fresh.date(2026, 11, 17))
    current = fresh.ChannelRow(
        "tuscaloosa_0177256", "UC74", "AL", fresh.date(2026, 11, 24)
    )
    quiet = fresh.ChannelRow("other_1", "UC00", "AL", fresh.date(2026, 11, 17))
    empty = fresh.ChannelRow("empty_1", "UC11", "AL", None)
    rss = {
        "UC74": fresh.date(2026, 11, 24),
        "UC00": None,
        "UC11": fresh.date(2026, 11, 24),
    }
    behind = fresh.channels_behind([row, quiet, empty], rss)
    assert [item.channel_id for item in behind] == ["UC74", "UC11"]
    assert fresh.channels_behind([current], {"UC74": fresh.date(2026, 11, 24)}) == []


def test_check_channels_waits_between_rss_reads():
    rows = [
        fresh.ChannelRow("a", "UC1", "AL", fresh.date(2026, 11, 17)),
        fresh.ChannelRow("b", "UC1", "AL", fresh.date(2026, 11, 17)),
        fresh.ChannelRow("c", "UC2", "GA", fresh.date(2026, 12, 1)),
    ]
    calls: list[str] = []
    gaps: list[float] = []

    def fetch(channel_id: str) -> str | None:
        calls.append(channel_id)
        return {"UC1": "2026-11-24", "UC2": "2026-12-01"}[channel_id]

    behind = fresh.check_channels(rows, fetch, gap_seconds=2.0, sleep=gaps.append)
    assert calls == ["UC1", "UC2"]
    assert gaps == [2.0]
    assert [item.jurisdiction_id for item in behind] == ["a", "b"]


def test_main_exits_nonzero_and_names_the_channel(monkeypatch, capsys):
    row = fresh.ChannelRow("tuscaloosa_0177256", "UC74", "AL", fresh.date(2026, 11, 17))
    monkeypatch.setattr(
        fresh, "load_channel_rows", lambda states: [row] if states == ["AL"] else []
    )

    def fetch(channel_id: str, *, raise_on_refusal: bool) -> str:
        assert raise_on_refusal
        return "2026-11-24"

    monkeypatch.setattr(
        "scrapers.youtube.youtube_channel_page.fetch_latest_upload_date_from_rss",
        fetch,
    )
    code = fresh.main(["--states", "AL", "--gap-seconds", "0"])
    out = capsys.readouterr().out
    assert code == 1
    assert "AL\ttuscaloosa_0177256\tUC74\t2026-11-17\t2026-11-24" in out


def test_a_refusal_stops_the_run_and_names_us(monkeypatch):
    """AGENTS.md: a 403 or 429 means stop, so the second channel is never asked for."""
    from scrapers.youtube import youtube_channel_page as page
    from core_lib.http import USER_AGENT as SHARED_USER_AGENT

    agents: list[str] = []

    class Refused:
        status_code = 429
        text = "slow down"

    def get(self, url, **_kwargs):
        agents.append(self.headers["User-Agent"])
        return Refused()

    monkeypatch.setattr(page.requests.Session, "get", get)
    monkeypatch.setattr(page, "require_vpn_for_url", lambda url: None)
    rows = [fresh.ChannelRow(j, c, "AL", None) for j, c in (("a", "UC1"), ("b", "UC2"))]
    monkeypatch.setattr(fresh, "load_channel_rows", lambda states: rows)
    assert fresh.main(["--states", "AL", "--gap-seconds", "0"]) == fresh.REFUSED_EXIT_CODE
    assert agents == [SHARED_USER_AGENT]
    assert page.fetch_latest_upload_date_from_rss("UC1") is None  # a one-off read still just has no date


def test_freshness_default_states_match_the_priority_script():
    text = PRIORITY_SCRIPT.read_text()
    match = re.search(r'^STATES="\$\{STATES:-([^}]+)\}"', text, re.MULTILINE)
    assert match is not None
    assert tuple(match.group(1).split(",")) == fresh.DEFAULT_FRESHNESS_STATES
