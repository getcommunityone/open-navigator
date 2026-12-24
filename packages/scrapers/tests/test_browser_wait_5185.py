"""#5185: the browser time limit covers a page's own render, not its wait for a free browser."""

from __future__ import annotations

import asyncio

import pytest
from scrapers.discovery import meetings_playwright_fetch as mpf
from scrapers.youtube import youtube_channel_discovery as ycd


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
