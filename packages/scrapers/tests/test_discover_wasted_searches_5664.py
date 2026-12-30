"""#5664: Discover stops asking YouTube once the day's searches are spent, and never searches for a shared host."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from scrapers.youtube import load_missing_county_channels as mod
from scrapers.youtube import youtube_api_keys as yk
from scrapers.youtube.youtube_channel_discovery import (
    YouTubeChannelDiscovery,
    is_shared_host,
)


@pytest.mark.parametrize(
    ("host", "shared"),
    [
        ("sites.google.com", True),
        ("www.facebook.com", True),
        ("m.facebook.com", True),
        ("swcd.mo.gov", True),
        ("tuscaloosa.com", False),
        ("cityofx.com", False),  # ends in "x.com" but isn't it
        ("mo.gov", False),
        ("", False),
    ],
)
def test_shared_hosts(host: str, shared: bool) -> None:
    assert is_shared_host(host) is shared


@pytest.mark.parametrize(
    ("website", "searched_by"),
    [("https://sites.google.com/view/our-town", "name"), ("https://www.tuscaloosa.com", "host")],
)
def test_a_place_on_a_shared_host_is_searched_by_its_name(
    monkeypatch: pytest.MonkeyPatch, website: str, searched_by: str
) -> None:
    monkeypatch.setenv(yk.KEY_ENV, "k0")
    asked: list[str] = []

    async def go() -> None:
        d = YouTubeChannelDiscovery()

        async def by_host(_url: str) -> list[dict[str, Any]]:
            asked.append("host")
            return []

        async def by_name(*_a: Any) -> list[dict[str, Any]]:
            asked.append("name")
            return []

        monkeypatch.setattr(d, "_search_youtube_by_domain", by_host)
        monkeypatch.setattr(d, "_search_youtube_api", by_name)
        monkeypatch.setattr(d, "_vidnav_can_search", lambda: False)
        monkeypatch.setattr(d, "_ytdlp_can_search", lambda: False)
        try:
            await d.discover_channels(
                "Tuscaloosa", "AL", homepage_url=website, skip_website_scrape=True, skip_handle_patterns=True
            )
        finally:
            await d.close()

    asyncio.run(go())
    assert asked == [searched_by]


def test_every_state_of_a_run_uses_the_same_keys(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    """The 2026-12-30 run was refused 285 times, because each state started with a pool that had forgotten."""
    monkeypatch.setenv(yk.STATE_FILE_ENV, str(tmp_path / "state.json"))
    pool = yk.YouTubeKeyPool([("K0", "k0")], persist=False)
    seen: list[Any] = []

    class FakeDiscovery:
        def __init__(self) -> None:
            self.key_pool = yk.YouTubeKeyPool([("K0", "k0")], persist=False)

        async def __aenter__(self) -> Any:
            return self

        async def __aexit__(self, *_exc: object) -> None:
            seen.append((self.key_pool is pool, self.key_pool.current_for_search()))
            self.key_pool.mark_search_exhausted("k0", reason="Search Queries per day")

    monkeypatch.setattr(mod, "YouTubeChannelDiscovery", FakeDiscovery)
    for state in ("AL", "GA"):
        asyncio.run(mod.discover_channels([], state, site_pool_size=0, key_pool=pool))
    assert seen == [(True, "k0"), (True, None)], "the second state knows the searches are spent"
