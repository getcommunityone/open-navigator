"""#5197: yt-dlp ``ytsearch:`` fallback in channel discovery when Google and VidNavigator cannot search.

No network: every extractor call is a fake."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from scrapers.youtube import youtube_api_keys as yk
from scrapers.youtube.vidnavigator_search import VidNavigatorSearch
from scrapers.youtube.youtube_channel_discovery import YouTubeChannelDiscovery
from scrapers.youtube.ytdlp_search import SWITCH_ENV, YtDlpSearch


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    for name in [yk.KEY_ENV] + [f"{yk.KEY_ENV}_{i}" for i in range(1, yk.MAX_NUMBERED_KEYS + 1)]:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv(yk.STATE_FILE_ENV, str(tmp_path / "keys.json"))
    monkeypatch.setattr(yk, "_DEFAULT_POOL", None)


def _entry(cid: str, channel: str, title: str = "Council Meeting", **extra: Any) -> dict[str, Any]:
    return {
        "id": "abcdefghijk",
        "title": title,
        "channel": channel,
        "channel_id": cid,
        "channel_url": f"https://www.youtube.com/@{cid}",
        "url": "https://www.youtube.com/watch?v=abcdefghijk",
        **extra,
    }


def test_disabled_by_env_switch(monkeypatch):
    for off in ("0", "false", "no", "off"):
        monkeypatch.setenv(SWITCH_ENV, off)
        s = YtDlpSearch.from_env()
        assert not s.can_search()
        assert run(s.search_videos("Tuscaloosa AL council meeting")) is None


def test_search_normalizes_entries_and_filters_shorts_and_upcoming():
    seen: list[tuple[str, int]] = []

    def fake_extract(query: str, max_results: int) -> dict[str, Any]:
        seen.append((query, max_results))
        return {
            "entries": [
                _entry("UCaaa", "City of A", "City Council Meeting"),
                _entry("UCbbb", "Short Channel", "Quick clip", url="https://www.youtube.com/shorts/xyz"),
                _entry("UCccc", "Upcoming", "Later", live_status="is_upcoming"),
                _entry("UCaaa", "City of A", "Planning Commission"),
            ]
        }

    s = YtDlpSearch(enabled=True, extractor=fake_extract)
    assert s.can_search()
    out = run(s.search_videos("A AL council meeting", max_results=10))
    assert seen == [("A AL council meeting", 10)]
    assert out is not None and len(out) == 4
    assert out[1]["is_short"] is True
    assert out[2]["is_upcoming"] is True
    assert s.calls == 1


def test_stops_after_five_consecutive_failures():
    def failing_extract(query: str, max_results: int) -> dict[str, Any]:
        raise RuntimeError("bot check")

    s = YtDlpSearch(enabled=True, extractor=failing_extract)
    for _ in range(5):
        assert run(s.search_videos("test query")) is None
    assert s.stopped_reason is not None
    assert not s.can_search()
    assert run(s.search_videos("ignored query")) is None
    assert s.calls == 5


def test_discovery_uses_ytdlp_only_when_google_and_vidnav_unavailable(monkeypatch):
    monkeypatch.setenv(yk.KEY_ENV, "")
    seen: list[str] = []

    def fake_extract(query: str, max_results: int) -> dict[str, Any]:
        seen.append(query)
        return {
            "entries": [
                _entry("UCtuscaloosa123", "City of Tuscaloosa", "Tuscaloosa City Council Meeting"),
                _entry("UCtuscaloosa123", "City of Tuscaloosa", "Regular Council Meeting"),
                _entry("UCothercity9999", "City of Birmingham", "Birmingham City Council Meeting"),
            ]
        }

    ytdlp = YtDlpSearch(enabled=True, extractor=fake_extract)
    vidnav = VidNavigatorSearch(None)
    discovery = YouTubeChannelDiscovery(youtube_api_key=None, vidnavigator=vidnav, ytdlp_search=ytdlp)

    assert not discovery.searches_spent()
    channels = run(discovery._search_ytdlp("Tuscaloosa", "AL", is_county=False))
    assert seen == ["Tuscaloosa AL council meeting"]
    assert discovery.ytdlp_searches_finished == 1
    assert channels[0]["channel_id"] == "UCtuscaloosa123"
    assert channels[0]["discovery_method"] == "ytdlp_search"
    assert channels[0]["ytdlp_query"] == "Tuscaloosa AL council meeting"


def test_discovery_does_not_call_ytdlp_when_vidnav_can_search(monkeypatch):
    monkeypatch.setenv("YOUTUBE_REQUIRE_VPN", "0")
    calls = 0

    def fake_extract(query: str, max_results: int) -> dict[str, Any]:
        nonlocal calls
        calls += 1
        return {"entries": []}

    class FakeVidNav(VidNavigatorSearch):
        def can_search(self) -> bool:
            return True

        async def search_videos(self, query: str, *, max_results: int = 20):
            return []

    ytdlp = YtDlpSearch(enabled=True, extractor=fake_extract)
    discovery = YouTubeChannelDiscovery(
        youtube_api_key=None,
        vidnavigator=FakeVidNav("key"),
        ytdlp_search=ytdlp,
    )

    channels = run(
        discovery.discover_channels(
            city_name="Tuscaloosa",
            state_code="AL",
            homepage_url=None,
            skip_search=False,
        )
    )
    assert isinstance(channels, list)
    assert calls == 0
