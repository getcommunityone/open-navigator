"""#3689: channel discovery stops spending days on a spent YouTube quota, dead hosts and search engines.

No network: every HTTP call is a fake."""

from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any

import httpx
import pytest
from loguru import logger
from scrapers.discovery import scrape_http as sh
from scrapers.youtube import youtube_api_keys as yk
from scrapers.youtube import youtube_channel_discovery as ycd
from scrapers.youtube.youtube_channel_discovery import YouTubeChannelDiscovery


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    for name in [yk.KEY_ENV] + [f"{yk.KEY_ENV}_{i}" for i in range(1, yk.MAX_NUMBERED_KEYS + 1)]:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv(yk.STATE_FILE_ENV, str(tmp_path / "state.json"))
    monkeypatch.setattr(yk, "_DEFAULT_POOL", None)
    sh.reset_dead_hosts()
    yield
    sh.reset_dead_hosts()


@pytest.fixture
def warnings():
    seen: list[str] = []
    sink = logger.add(lambda m: seen.append(m.record["message"]), level="WARNING")
    yield seen
    logger.remove(sink)


class FakeResponse:
    def __init__(self, status: int, body: Any = None, text: str = "") -> None:
        self.status_code = status
        self._body = body
        self.text = text
        self.headers: dict[str, str] = {}

    def json(self):
        if self._body is None:
            raise ValueError("no json")
        return self._body


# -- 1. the YouTube API ---------------------------------------------------------------------------------------
def test_429_on_search_skips_every_later_search_and_logs_once(monkeypatch, warnings):
    monkeypatch.setenv(yk.KEY_ENV, "k0")
    calls: list[str] = []

    async def fake_get(client, url, **kw):
        calls.append(url)
        return FakeResponse(429, {"error": {"code": 429, "message": "slow down"}})

    monkeypatch.setattr(ycd, "async_get_with_vpn_bypass", fake_get)
    d = YouTubeChannelDiscovery()
    for i in range(5):
        assert run(d._search_youtube_api(f"Town{i}", "GA")) == []
    assert len(calls) == 1, "only the first search reaches the API"
    assert sum("API search stopped" in w for w in warnings) == 1
    assert d.api_search_stopped


def test_all_keys_quota_exceeded_stops_search_once(monkeypatch, warnings):
    monkeypatch.setenv(yk.KEY_ENV, "k0")
    quota = {"error": {"code": 403, "message": "q", "errors": [{"reason": "dailyLimitExceeded"}]}}
    calls: list[str] = []

    async def fake_get(client, url, **kw):
        calls.append(url)
        return FakeResponse(403, quota)

    monkeypatch.setattr(ycd, "async_get_with_vpn_bypass", fake_get)
    d = YouTubeChannelDiscovery()
    for i in range(4):
        run(d._search_youtube_by_domain(f"https://town{i}.gov"))
    assert len(calls) == 1
    assert sum("API search stopped" in w for w in warnings) == 1


# -- 2. dead hosts --------------------------------------------------------------------------------------------
def _patch_failing_network(monkeypatch, exc_factory, route_up: bool):
    attempts: list[str] = []

    async def failing(client, url, **kw):
        attempts.append(url)
        raise exc_factory()

    def failing_direct(client, url, kw, exc):
        raise exc

    monkeypatch.setattr(sh, "_async_get_with_vpn_bypass", failing)
    monkeypatch.setattr("scrapers.net.direct._retry_direct", failing_direct)

    def fake_require_vpn(**kw):
        if not route_up:
            raise RuntimeError("vpn flapping")

    monkeypatch.setattr("scrapers.youtube.vpn_guard.require_vpn", fake_require_vpn)
    return attempts


def test_connect_timeout_with_route_up_marks_host_dead_and_skips_it(monkeypatch):
    attempts = _patch_failing_network(monkeypatch, lambda: httpx.ConnectTimeout("t"), route_up=True)
    with pytest.raises(httpx.ConnectTimeout):
        run(sh.async_get_with_vpn_bypass(None, "https://www.deadtown.gov/"))
    assert sh.host_is_dead("https://www.deadtown.gov/search?q=x")
    with pytest.raises(sh.DeadHostSkipped):
        run(sh.async_get_with_vpn_bypass(None, "https://www.deadtown.gov/search?q=youtube"))
    assert len(attempts) == 1, "no retry reaches a dead host"
    assert not sh.host_is_dead("https://www.other.gov/")


def test_dns_failure_marks_host_dead(monkeypatch):
    _patch_failing_network(
        monkeypatch, lambda: httpx.ConnectError("[Errno -2] Name or service not known"), route_up=True
    )
    with pytest.raises(httpx.ConnectError):
        run(sh.async_get_with_vpn_bypass(None, "https://nxdomain.example.gov/"))
    assert sh.host_is_dead("https://nxdomain.example.gov/x")


def test_vpn_blip_does_not_mark_a_good_host_dead(monkeypatch):
    attempts = _patch_failing_network(monkeypatch, lambda: httpx.ConnectTimeout("t"), route_up=False)
    for _ in range(2):
        with pytest.raises(httpx.ConnectTimeout):
            run(sh.async_get_with_vpn_bypass(None, "https://www.goodtown.gov/"))
    assert not sh.host_is_dead("https://www.goodtown.gov/")
    assert len(attempts) == 2, "the host is tried again once the route is back"


def test_connection_reset_does_not_mark_host_dead(monkeypatch):
    _patch_failing_network(monkeypatch, lambda: httpx.ConnectError("connection reset by peer"), route_up=True)
    with pytest.raises(httpx.ConnectError):
        run(sh.async_get_with_vpn_bypass(None, "https://www.resettown.gov/"))
    assert not sh.host_is_dead("https://www.resettown.gov/")


def test_home_line_retry_still_runs_once_before_a_host_is_marked(monkeypatch):
    retries: list[str] = []

    async def failing(client, url, **kw):
        raise httpx.ConnectTimeout("t")

    def direct(client, url, kw, exc):
        retries.append(url)
        raise exc

    monkeypatch.setattr(sh, "_async_get_with_vpn_bypass", failing)
    monkeypatch.setattr("scrapers.net.direct._retry_direct", direct)
    monkeypatch.setattr("scrapers.youtube.vpn_guard.require_vpn", lambda **kw: None)
    for _ in range(3):
        with pytest.raises((httpx.ConnectError, httpx.ConnectTimeout)):
            run(sh.async_get_with_vpn_bypass(None, "https://www.slow.gov/"))
    assert retries == ["https://www.slow.gov/"], "one home-line retry, then the host is skipped"


# -- 3. no search engine ----------------------------------------------------------------------------------------
ENGINE_URLS = [
    "https://www.google.com/search?q=youtube+meeting&sitesearch=www.historicmidway.com",
    "https://google.com/search?q=x",
    "https://www.bing.com/search?q=x",
    "https://duckduckgo.com/?q=x",
    "https://api.duckduckgo.com/?q=x",
    "https://search.yahoo.com/search?p=x",
    "https://www.google.co.uk/search?q=x",
]


@pytest.mark.parametrize("url", ENGINE_URLS)
def test_search_engine_urls_are_recognised(url):
    assert sh.is_search_engine_url(url)


@pytest.mark.parametrize(
    "url", ["https://www.cityofmidway.gov/search?q=x", "https://search.example.gov/?q=x", "https://ask.example.us/"]
)
def test_a_towns_own_search_is_not_a_search_engine(url):
    assert not sh.is_search_engine_url(url)


GOOGLE_CSE_HOME = """<html><body>
<form action="https://www.google.com/search" method="get" class="search-form">
  <input type="hidden" name="sitesearch" value="www.historicmidway.com">
  <input type="text" name="q"></form>
<form action="/search" method="get" id="site-search"><input type="text" name="q"></form>
</body></html>"""


def test_discovery_never_requests_a_search_engine(monkeypatch):
    requested: list[str] = []

    async def fake_get(client, url, **kw):
        requested.append(url)
        if url.rstrip("/") == "https://www.historicmidway.com":
            return FakeResponse(200, text=GOOGLE_CSE_HOME)
        return FakeResponse(404, text="")

    async def fake_playwright(self, url):
        requested.append(url)
        return None

    monkeypatch.setattr(ycd, "async_get_with_vpn_bypass", fake_get)
    monkeypatch.setattr(YouTubeChannelDiscovery, "_fetch_search_html_via_playwright", fake_playwright)
    d = YouTubeChannelDiscovery()
    channels, status = run(d.scrape_website_with_status("https://www.historicmidway.com"))
    assert channels == [] and status == ""
    assert requested, "the site's own pages were tried"
    assert not [u for u in requested if sh.is_search_engine_url(u)], requested
    assert any(u.startswith("https://www.historicmidway.com/search?") for u in requested)


def test_playwright_refuses_a_search_engine_page(monkeypatch):
    from scrapers.discovery import meetings_playwright_fetch as mpf

    monkeypatch.setattr(mpf, "playwright_fallback_enabled", lambda: True)
    html, reason, _ = run(mpf.fetch_html_via_playwright(ENGINE_URLS[0], timeout_ms=1000))
    assert html is None and reason == "search_engine_refused"


def test_no_discovery_source_builds_a_search_engine_url():
    root = Path(ycd.__file__).resolve().parents[1]  # packages/scrapers/src/scrapers
    pattern = re.compile(r"(google\.[a-z.]+/search|bing\.com/search|duckduckgo\.com|search\.yahoo\.com)", re.I)
    allowed = {"scrape_http.py"}  # holds the block list itself
    offenders = []
    for path in root.rglob("*.py"):
        if path.name in allowed:
            continue
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if pattern.search(line) and "refus" not in line.lower() and not line.lstrip().startswith("#"):
                offenders.append(f"{path.relative_to(root)}:{n}: {line.strip()[:100]}")
    assert not offenders, offenders


# -- 4. guessed site-search URLs ------------------------------------------------------------------------------
def test_no_guessed_search_urls_when_the_homepage_did_not_load(monkeypatch):
    requested: list[str] = []

    async def fake_get(client, url, **kw):
        requested.append(url)
        raise httpx.ConnectTimeout("t")

    monkeypatch.setattr(ycd, "async_get_with_vpn_bypass", fake_get)
    monkeypatch.setattr(sh, "_dead_hosts", sh._dead_hosts)

    async def no_pw(self, url):
        requested.append("PW " + url)
        return None

    monkeypatch.setattr(YouTubeChannelDiscovery, "_fetch_search_html_via_playwright", no_pw)
    d = YouTubeChannelDiscovery()
    channels, status = run(d.scrape_website_with_status("https://www.mettercandler.com"))
    assert channels == [] and status == "fetch_failed"
    assert requested == ["https://www.mettercandler.com"] or all("/search" not in u for u in requested)


def test_guessed_search_urls_are_tried_once_not_per_query(monkeypatch):
    requested: list[str] = []

    async def fake_get(client, url, **kw):
        requested.append(url)
        if url.rstrip("/") == "https://www.town.gov":
            return FakeResponse(200, text="<html><body>hello</body></html>")
        return FakeResponse(404, text="")

    async def no_pw(self, url):
        return None

    monkeypatch.setattr(ycd, "async_get_with_vpn_bypass", fake_get)
    monkeypatch.setattr(YouTubeChannelDiscovery, "_fetch_search_html_via_playwright", no_pw)
    d = YouTubeChannelDiscovery()
    run(d.scrape_website_with_status("https://www.town.gov"))
    guessed = [u for u in requested if "/search" in u or "/?s=" in u]
    assert guessed, "guessed URLs are tried once on a host whose homepage loaded"
    assert len(guessed) == len(set(guessed)) and all("youtube+meeting" in u for u in guessed)
