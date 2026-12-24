"""#5185: nothing in line for a browser is dropped, and no website is read while finished ones wait behind it."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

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
    assert order.index("quick") < order.index("stored")  # the slow site holds up only its own place
