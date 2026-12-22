"""#4822: TLS errors skip the browser fallback and Playwright fallback is bounded by a total wall-clock timeout."""

from __future__ import annotations

import asyncio
import ssl
import sys
import time
import types

import httpx
import pytest

from scrapers.discovery import meetings_playwright_fetch as mpf
from scrapers.youtube import youtube_channel_discovery as ycd
from scrapers.youtube.discover_offload_worker import outcome_for
from scrapers.youtube.youtube_channel_discovery import YouTubeChannelDiscovery


def run(coro):
    return asyncio.run(coro)


def _chained_tls_error() -> httpx.ConnectError:
    err = httpx.ConnectError("[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: certificate has expired")
    err.__cause__ = ssl.SSLCertVerificationError(1, "certificate has expired")
    return err


@pytest.mark.parametrize(
    "exc_factory",
    [
        _chained_tls_error,
        lambda: ssl.SSLError("TLS handshake failure"),
        lambda: httpx.ConnectError("SSL: CERTIFICATE_VERIFY_FAILED"),
    ],
)
def test_tls_error_skips_browser_and_reports_fetch_failed_tls(monkeypatch, exc_factory) -> None:
    pw_called: list[str] = []

    async def fake_get(client, url, **kw):
        raise exc_factory()

    async def fake_pw(self, url):
        pw_called.append(url)
        return "<html>should not run</html>"

    monkeypatch.setattr(ycd, "async_get_town_site", fake_get)
    monkeypatch.setattr(YouTubeChannelDiscovery, "_fetch_search_html_via_playwright", fake_pw)

    d = YouTubeChannelDiscovery()
    channels, status = run(d.scrape_website_with_status("https://www.monterioschool.org"))
    assert channels == []
    assert status == "fetch_failed:tls"
    assert pw_called == []
    assert outcome_for(status, channels) == "error"


def test_playwright_fallback_times_out_within_limit(monkeypatch) -> None:
    async def hanging_pw(url, *, timeout_ms, user_agent=None):
        await asyncio.sleep(10)
        return "<html>never</html>", "", url

    monkeypatch.setattr(ycd, "_PLAYWRIGHT_TOTAL_TIMEOUT_S", 0.05)
    monkeypatch.setattr(mpf, "playwright_fallback_enabled", lambda: True)
    monkeypatch.setattr(mpf, "fetch_html_via_playwright", hanging_pw)

    d = YouTubeChannelDiscovery()
    started = time.monotonic()
    html = run(d._fetch_search_html_via_playwright("https://www.example-slow.org"))
    elapsed = time.monotonic() - started

    assert html is None
    assert elapsed < 1.0


def test_fetch_html_via_playwright_bounds_hung_browser_launch(monkeypatch) -> None:
    class _HangingChromium:
        async def launch(self, **kw):
            await asyncio.sleep(10)

    class _FakeP:
        chromium = _HangingChromium()

    class _FakeAsyncPlaywrightCM:
        async def __aenter__(self):
            return _FakeP()

        async def __aexit__(self, *args):
            return False

    fake_mod = types.ModuleType("playwright.async_api")
    fake_mod.async_playwright = lambda: _FakeAsyncPlaywrightCM()
    monkeypatch.setitem(sys.modules, "playwright.async_api", fake_mod)
    monkeypatch.setattr(mpf, "playwright_fallback_enabled", lambda: True)
    monkeypatch.setattr(mpf, "_PLAYWRIGHT_MIN_TOTAL_TIMEOUT_S", 0.05)
    monkeypatch.setattr(mpf, "_PLAYWRIGHT_OVERHEAD_TIMEOUT_S", 0.0)
    monkeypatch.setattr(mpf, "_pw_sem_instance", None)

    started = time.monotonic()
    html, reason, final = run(mpf.fetch_html_via_playwright("https://www.example-hang.org", timeout_ms=50))
    elapsed = time.monotonic() - started

    assert html is None
    assert reason.startswith("playwright_timeout_")
    assert final == "https://www.example-hang.org"
    assert elapsed < 1.0


def test_non_tls_error_still_falls_back_to_browser(monkeypatch) -> None:
    pw_called: list[str] = []

    async def fake_get(client, url, **kw):
        raise httpx.ReadTimeout("timed out")

    async def fake_pw(self, url):
        pw_called.append(url)
        return None

    monkeypatch.setattr(ycd, "async_get_town_site", fake_get)
    monkeypatch.setattr(YouTubeChannelDiscovery, "_fetch_search_html_via_playwright", fake_pw)

    d = YouTubeChannelDiscovery()
    channels, status = run(d.scrape_website_with_status("https://www.example-timeout.org"))
    assert channels == []
    assert status == "fetch_failed"
    assert pw_called == ["https://www.example-timeout.org"]
