"""#5185: nothing in line for a browser is dropped, and no website is read while finished ones wait behind it."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any, Self

import pytest
from scrapers.discovery import meetings_playwright_fetch as mpf
from scrapers.youtube import load_missing_county_channels as mod
from scrapers.youtube import youtube_channel_discovery as ycd
from scrapers.youtube.discover_speed import SharedSiteReads


def test_a_page_that_waits_longer_than_the_limit_is_still_opened(monkeypatch: pytest.MonkeyPatch) -> None:
    now = most = 0

    async def render(url: str, *, timeout_ms: int, user_agent: str | None = None) -> tuple[str, str, str]:
        nonlocal now, most
        now += 1
        most = max(most, now)
        await asyncio.sleep(0.1)
        now -= 1
        return f"<html>{url}</html>", "", url

    monkeypatch.delenv("YOUTUBE_PLAYWRIGHT_CONCURRENCY", raising=False)
    monkeypatch.setattr(ycd, "_PLAYWRIGHT_TOTAL_TIMEOUT_S", 0.25)
    monkeypatch.setattr(mpf, "playwright_fallback_enabled", lambda: True)
    monkeypatch.setattr(mpf, "fetch_html_via_playwright", render)
    urls = [f"https://town{i}.gov" for i in range(6)]  # the last waits 0.5 s, twice the limit

    async def all_at_once() -> list[str | None]:
        d = ycd.YouTubeChannelDiscovery()
        return await asyncio.gather(*(d._fetch_search_html_via_playwright(u) for u in urls))

    assert asyncio.run(all_at_once()) == [f"<html>{u}</html>" for u in urls]
    assert most == 1


def test_a_place_with_a_stored_link_waits_for_its_website_like_the_others() -> None:
    def row(jid: str, url: str, stored: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "jurisdiction_id": jid, "geoid": jid, "entity": "cities", "website_url": url, "population": 1,
            "scraped_youtube_channels": stored, "site_checked_at": None,
        }

    class Reader:
        async def read_site(self, url: str) -> str:
            await asyncio.sleep(1.5 if "slow" in url else 0.01)
            return url

    @asynccontextmanager
    async def reader() -> AsyncIterator[Reader]:
        yield Reader()

    link = [{"channel_id": "UC1"}]
    rows = [row("stored", "https://slow.gov", link), row("quick", "https://b.gov", []), row("no site", "", link)]
    shared: SharedSiteReads[str] = SharedSiteReads(reader, size=2)
    try:
        shared.queue([(mod.row_key(r), r["website_url"]) for r in rows if r["website_url"]])
        order = []
        for _n, batch in mod.as_websites_arrive({0: rows}, shared, 60):
            for r in batch:
                assert not r["website_url"] or shared._pool._tasks[mod.row_key(r)].done()
                order.append(r["jurisdiction_id"])
    finally:
        shared.close()
    assert order[0] == "no site" and sorted(order) == ["no site", "quick", "stored"]


def test_an_accepted_stored_link_drops_its_read_ahead(monkeypatch: pytest.MonkeyPatch) -> None:
    """#5194: when a stored channel link is accepted, its read-ahead entry is dropped from SharedSiteReads."""
    stored_channel = {
        "channel_id": "UC1234567890123456789012",
        "channel_url": "https://www.youtube.com/channel/UC1234567890123456789012",
        "channel_title": "Tuscaloosa County Official",
        "discovery_method": "website_scrape",
        "video_count": 20,
    }
    row = {
        "jurisdiction_id": "j-stored",
        "geoid": "01125",
        "county_name": "Tuscaloosa County",
        "entity": "counties",
        "jurisdiction_type": "county",
        "website_url": "https://tuscco.com",
        "population": 100000,
        "scraped_youtube_channels": [stored_channel],
        "site_checked_at": None,
    }

    class Reader:
        async def read_site(self, url: str) -> str:
            await asyncio.sleep(0.01)
            return url

    class FakeDiscovery:
        def __init__(self) -> None:
            self.key_pool = type("KP", (), {"has_keys": False})()

        async def __aenter__(self) -> Self:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

    @asynccontextmanager
    async def reader() -> AsyncIterator[Reader]:
        yield Reader()

    monkeypatch.setattr(mod, "YouTubeChannelDiscovery", FakeDiscovery)
    monkeypatch.setattr(mod, "choose_scraped_channel", lambda *a, **kw: stored_channel)
    monkeypatch.setattr(mod, "_scraped_channel_rejection", lambda *a, **kw: None)

    shared: SharedSiteReads[str] = SharedSiteReads(reader, size=1)
    try:
        key = mod.row_key(row)
        shared.queue([(key, row["website_url"])])
        shared.wait_ready(at_least=1, timeout=2.0)
        assert shared._pool is not None and key in shared._pool._tasks

        out = asyncio.run(mod.discover_channels([row], "AL", site_reads=shared))
        assert len(out) == 1
        assert out[0]["channel_id"] == stored_channel["channel_id"]

        # Wait briefly for call_soon_threadsafe(_drop) on the SharedSiteReads loop.
        assert shared._pool is not None
        import time

        deadline = time.monotonic() + 2.0
        while key in shared._pool._tasks and time.monotonic() < deadline:
            time.sleep(0.02)
        assert key not in shared._pool._tasks
        assert key in shared._taken
    finally:
        shared.close()
