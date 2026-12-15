"""#3689: channel discovery stops spending days on a spent YouTube quota, dead hosts and search engines.

No network: every HTTP call is a fake."""

from __future__ import annotations

import asyncio
import itertools
import re
from pathlib import Path
from typing import Any

import httpx
import pytest
from loguru import logger
from scrapers.discovery import dead_hosts as dh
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
    dh.reset_dead_hosts()
    yield
    dh.reset_dead_hosts()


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
QUOTA = {"error": {"code": 403, "message": "q", "errors": [{"reason": "dailyLimitExceeded"}]}}


def test_429_on_every_key_skips_later_searches_and_logs_once(monkeypatch, warnings):
    monkeypatch.setenv(yk.KEY_ENV, "k0")
    calls: list[str] = []

    async def fake_get(client, url, **kw):
        calls.append(url)
        return FakeResponse(429, QUOTA)

    monkeypatch.setattr(ycd, "async_get_with_vpn_bypass", fake_get)
    d = YouTubeChannelDiscovery()
    for i in range(5):
        assert run(d._search_youtube_api(f"Town{i}", "GA")) == []
    assert len(calls) == 1, "only the first search reaches the API"
    assert sum("API search stopped" in w for w in warnings) == 1
    assert d.api_calls_skipped == 5, "every search counts as skipped, so the place is not stamped as checked"


def test_429_tries_the_next_key_before_stopping(monkeypatch):
    monkeypatch.setenv(yk.KEY_ENV, "k0")
    monkeypatch.setenv(f"{yk.KEY_ENV}_2", "k2")
    keys: list[str] = []

    async def fake_get(client, url, params=None, **kw):
        keys.append(params["key"])
        if params["key"] == "k0":
            return FakeResponse(429, QUOTA)
        return FakeResponse(200, {"items": []})

    monkeypatch.setattr(ycd, "async_get_with_vpn_bypass", fake_get)
    d = YouTubeChannelDiscovery()
    run(d._search_youtube_api("Town", "GA"))
    assert keys == ["k0", "k2"]
    assert not d.api_search_stopped


def test_a_short_rate_limit_waits_once_then_sets_the_key_aside(monkeypatch):
    monkeypatch.setenv(yk.KEY_ENV, "k0")
    monkeypatch.setenv(f"{yk.KEY_ENV}_2", "k2")
    keys: list[str] = []
    slept: list[float] = []

    async def fake_get(client, url, params=None, **kw):
        keys.append(params["key"])
        return FakeResponse(429) if params["key"] == "k0" else FakeResponse(200, {"items": []})

    async def fake_sleep(s):
        slept.append(s)

    monkeypatch.setattr(ycd, "async_get_with_vpn_bypass", fake_get)
    monkeypatch.setattr(ycd.asyncio, "sleep", fake_sleep)
    d = YouTubeChannelDiscovery()
    run(d._search_youtube_api("Town", "GA"))
    assert keys == ["k0", "k0", "k2"] and len(slept) == 1


def test_searches_resume_after_the_midnight_pacific_reset(monkeypatch):
    from datetime import UTC, datetime, timedelta

    monkeypatch.setenv(yk.KEY_ENV, "k0")
    calls: list[str] = []

    async def fake_get(client, url, **kw):
        calls.append(url)
        return FakeResponse(429, QUOTA) if len(calls) == 1 else FakeResponse(200, {"items": []})

    monkeypatch.setattr(ycd, "async_get_with_vpn_bypass", fake_get)
    d = YouTubeChannelDiscovery()
    run(d._search_youtube_api("A", "GA"))
    run(d._search_youtube_api("B", "GA"))
    assert len(calls) == 1 and d.api_search_stopped
    later = datetime.now(UTC) + timedelta(days=1, hours=1)
    monkeypatch.setattr(d.key_pool, "_clock", lambda: later)
    run(d._search_youtube_api("C", "GA"))
    assert len(calls) == 2 and not d.api_search_stopped


def test_a_failed_api_search_counts_as_skipped(monkeypatch):
    monkeypatch.setenv(yk.KEY_ENV, "k0")

    async def fake_get(client, url, **kw):
        return FakeResponse(500, text="<html>oops</html>")

    monkeypatch.setattr(ycd, "async_get_with_vpn_bypass", fake_get)
    d = YouTubeChannelDiscovery()
    assert run(d._search_youtube_api("Town", "GA")) == []
    assert d.api_calls_skipped >= 1


# -- 2. dead hosts --------------------------------------------------------------------------------------------
class Net:
    """A fake network: ``fail`` is the exception every town-site GET raises until ``up`` is set."""

    def __init__(self, monkeypatch, exc_factory, healthy=False):
        self.attempts: list[str] = []
        self.up = False
        self.healthy = healthy
        self.checks = 0
        self.clock = 1000.0

        async def get(client, url, **kw):
            self.attempts.append(url)
            if self.up:
                return FakeResponse(200, text="ok")
            raise exc_factory()

        def route_is_healthy():
            self.checks += 1
            return self.healthy

        monkeypatch.setattr(dh, "async_get_with_vpn_bypass", get)
        monkeypatch.setattr(dh, "route_is_healthy", route_is_healthy)
        monkeypatch.setattr(dh, "_clock", lambda: self.clock)


def dns_err():
    return httpx.ConnectError("[Errno -3] Temporary failure in name resolution")


def test_twenty_hosts_fail_once_during_a_dns_blip_then_recover(monkeypatch):
    net = Net(monkeypatch, dns_err, healthy=False)  # DNS is still down when the check runs

    async def go():
        for i in range(25):
            with pytest.raises(httpx.ConnectError):
                await dh.async_get_town_site(None, f"https://www.town{i}.gov/")
        net.up = True
        return [await dh.async_get_town_site(None, f"https://www.town{i}.gov/") for i in range(25)]

    results = run(go())
    assert all(r.status_code == 200 for r in results), "no good host was marked dead"
    assert not any(dh.host_is_dead(f"https://www.town{i}.gov/") for i in range(25))


def test_a_dead_host_is_marked_only_after_a_healthy_check_and_expires(monkeypatch):
    net = Net(monkeypatch, lambda: httpx.ConnectTimeout("t"), healthy=True)
    with pytest.raises(httpx.ConnectTimeout):
        run(dh.async_get_town_site(None, "https://www.deadtown.gov/"))
    assert dh.host_is_dead("https://www.deadtown.gov/search?q=x")
    with pytest.raises(dh.DeadHostSkipped):
        run(dh.async_get_town_site(None, "https://www.deadtown.gov/search?q=youtube"))
    assert len(net.attempts) == 1, "no retry reaches a dead host"
    assert not dh.host_is_dead("https://www.other.gov/")
    net.clock += dh.DEFAULT_TTL_SECONDS + 1
    assert not dh.host_is_dead("https://www.deadtown.gov/"), "the mark expires"


def test_concurrent_failures_share_one_route_check(monkeypatch):
    net = Net(monkeypatch, lambda: httpx.ConnectTimeout("t"), healthy=True)
    import time

    def slow_check():
        net.checks += 1
        time.sleep(0.2)
        return True

    monkeypatch.setattr(dh, "route_is_healthy", slow_check)

    async def go():
        await asyncio.gather(
            *(dh.async_get_town_site(None, f"https://www.t{i}.gov/") for i in range(10)),
            return_exceptions=True,
        )

    run(go())
    assert net.checks == 1


def test_the_route_check_does_not_block_the_event_loop(monkeypatch):
    Net(monkeypatch, lambda: httpx.ConnectTimeout("t"))
    import time

    monkeypatch.setattr(dh, "route_is_healthy", lambda: (time.sleep(0.5), False)[1])
    ticks: list[float] = []

    async def go():
        async def ticker():
            for _ in range(4):
                ticks.append(time.monotonic())
                await asyncio.sleep(0.05)

        await asyncio.gather(
            ticker(), dh.async_get_town_site(None, "https://www.x.gov/"), return_exceptions=True
        )

    run(go())
    assert max(b - a for a, b in itertools.pairwise(ticks)) < 0.3, "the loop kept ticking during the check"


@pytest.mark.parametrize(
    "url",
    [
        "https://www.googleapis.com/youtube/v3/search",
        "https://www.youtube.com/@x",
        "https://webapi.legistar.com/v1/x/events",
        "https://vimeo.com/123",
        "https://townname.granicus.com/ViewPublisher.php",
    ],
)
def test_api_and_vendor_hosts_are_never_marked(monkeypatch, url):
    net = Net(monkeypatch, lambda: httpx.ConnectTimeout("t"), healthy=True)
    with pytest.raises(httpx.ConnectTimeout):
        run(dh.async_get_town_site(None, url))
    assert not dh.host_is_dead(url) and net.checks == 0


def test_the_shared_fetch_helper_never_skips_hosts(monkeypatch):
    """Platform readers use ``async_get_with_vpn_bypass`` and keep their behaviour: no registry there."""
    assert not hasattr(sh, "host_is_dead") and not hasattr(sh, "mark_host_dead_if_route_up")


def test_connection_reset_does_not_mark_host_dead(monkeypatch):
    net = Net(monkeypatch, lambda: httpx.ConnectError("connection reset by peer"), healthy=True)
    with pytest.raises(httpx.ConnectError):
        run(dh.async_get_town_site(None, "https://www.resettown.gov/"))
    assert not dh.host_is_dead("https://www.resettown.gov/") and net.checks == 0


def test_a_failed_home_line_retry_of_another_kind_does_not_mark(monkeypatch):
    net = Net(monkeypatch, lambda: httpx.ConnectTimeout("t"), healthy=True)

    async def get(client, url, **kw):
        exc = httpx.ConnectTimeout("t")
        exc.direct_failure = httpx.ConnectError("connection reset")
        raise exc

    monkeypatch.setattr(dh, "async_get_with_vpn_bypass", get)
    with pytest.raises(httpx.ConnectTimeout):
        run(dh.async_get_town_site(None, "https://www.mixed.gov/"))
    assert not dh.host_is_dead("https://www.mixed.gov/") and net.checks == 0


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
    "url", ["https://www.cityofmidway.gov/search?q=x", "https://search.example.gov/?q=x", "https://ask.example.us/",
     "https://sites.google.com/view/town", "https://docs.google.com/document/d/x", "https://drive.google.com/x"]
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

    monkeypatch.setattr(ycd, "async_get_town_site", fake_get)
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
    pattern = re.compile(r"(google\.[a-z.]+/search|bing\.com/search|duckduckgo\.com|search\.yahoo\.com)", re.IGNORECASE)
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

    monkeypatch.setattr(ycd, "async_get_town_site", fake_get)

    async def no_pw(self, url):
        requested.append("PW " + url)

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

    monkeypatch.setattr(ycd, "async_get_town_site", fake_get)
    monkeypatch.setattr(YouTubeChannelDiscovery, "_fetch_search_html_via_playwright", no_pw)
    d = YouTubeChannelDiscovery()
    run(d.scrape_website_with_status("https://www.town.gov"))
    guessed = [u for u in requested if "/search" in u or "/?s=" in u]
    assert guessed, "guessed URLs are tried once on a host whose homepage loaded"
    assert len(guessed) == len(set(guessed)) and all("youtube+meeting" in u for u in guessed)


def test_site_search_stops_on_the_first_403_or_429(monkeypatch):
    requested: list[str] = []

    async def fake_get(client, url, **kw):
        requested.append(url)
        if url.rstrip("/") == "https://www.casselberry.org":
            return FakeResponse(200, text="<html><body>hello</body></html>")
        return FakeResponse(429, text="slow down")

    async def no_pw(self, url):
        requested.append("PW " + url)

    monkeypatch.setattr(ycd, "async_get_town_site", fake_get)
    monkeypatch.setattr(YouTubeChannelDiscovery, "_fetch_search_html_via_playwright", no_pw)
    d = YouTubeChannelDiscovery()
    channels, _ = run(d.scrape_website_with_status("https://www.casselberry.org"))
    assert channels == []
    after_home = requested[1:]
    assert len(after_home) == 1, f"one blocked request, then stop: {after_home}"


# -- R1: the search allowance is separate from a key's other calls -----------------------------------------------
SEARCH_PER_DAY = {
    "error": {
        "code": 429,
        "message": "Quota exceeded for quota metric 'Search Queries' and limit 'Search Queries per day' of service "
        "'youtube.googleapis.com'",
        "errors": [{"reason": "rateLimitExceeded", "domain": "googleapis.com"}],
    }
}


def test_search_per_day_429_leaves_the_key_usable_for_other_calls(monkeypatch, tmp_path):
    monkeypatch.setenv(yk.KEY_ENV, "k0")
    slept: list[float] = []
    calls: list[tuple[str, str]] = []

    async def fake_get(client, url, params=None, **kw):
        endpoint = url.rsplit("/", 1)[-1]
        calls.append((endpoint, params["key"]))
        if endpoint == "search":
            return FakeResponse(429, SEARCH_PER_DAY)
        return FakeResponse(200, {"items": [{"id": "UC1"}]})

    async def fake_sleep(s):
        slept.append(s)

    monkeypatch.setattr(ycd, "async_get_with_vpn_bypass", fake_get)
    monkeypatch.setattr(ycd.asyncio, "sleep", fake_sleep)
    d = YouTubeChannelDiscovery()
    assert run(d._search_youtube_api("Town", "GA")) == []
    assert slept == [] and [c for c in calls if c[0] == "search"] == [("search", "k0")], "'per day' means spent: no wait, no retry"
    assert d.api_search_stopped
    stats = run(d._channel_stats(["UC1"], "stats"))
    assert "UC1" in stats, "channels.list still works on the same key"
    # the shared whole-key state is untouched: another process still gets the key
    assert yk.youtube_api_key() == "k0"
    assert not (tmp_path / "state.json").exists()


def test_search_allowance_is_per_key(monkeypatch):
    monkeypatch.setenv(yk.KEY_ENV, "k0")
    monkeypatch.setenv(f"{yk.KEY_ENV}_2", "k2")
    keys: list[str] = []

    async def fake_get(client, url, params=None, **kw):
        keys.append(params["key"])
        return FakeResponse(429, SEARCH_PER_DAY) if params["key"] == "k0" else FakeResponse(200, {"items": []})

    monkeypatch.setattr(ycd, "async_get_with_vpn_bypass", fake_get)
    d = YouTubeChannelDiscovery()
    run(d._search_youtube_api("A", "GA"))
    run(d._search_youtube_api("B", "GA"))
    assert keys == ["k0", "k2", "k2"], "k0 is not asked to search again today"
    assert d.key_pool.current() == "k0", "k0 is still in the general pool"


def test_retry_after_longer_than_the_cap_goes_to_the_next_key(monkeypatch):
    monkeypatch.setenv(yk.KEY_ENV, "k0")
    monkeypatch.setenv(f"{yk.KEY_ENV}_2", "k2")
    keys: list[str] = []
    slept: list[float] = []

    async def fake_get(client, url, params=None, **kw):
        keys.append(params["key"])
        if params["key"] == "k0":
            r = FakeResponse(429, {"error": {"code": 429, "message": "slow down"}})
            r.headers["retry-after"] = "90"
            return r
        return FakeResponse(200, {"items": []})

    async def fake_sleep(s):
        slept.append(s)

    monkeypatch.setattr(ycd, "async_get_with_vpn_bypass", fake_get)
    monkeypatch.setattr(ycd.asyncio, "sleep", fake_sleep)
    d = YouTubeChannelDiscovery()
    run(d._search_youtube_api("A", "GA"))
    assert keys == ["k0", "k2"] and slept == []


# -- R2: a cancelled caller must not strand the shared route check ----------------------------------------------
def test_cancelling_the_first_caller_does_not_hang_later_dead_hosts(monkeypatch):
    Net(monkeypatch, lambda: httpx.ConnectTimeout("t"))
    import threading

    gate = threading.Event()
    state = {"first": True}

    def check():
        if state["first"]:
            state["first"] = False
            gate.wait(2)
        return True

    monkeypatch.setattr(dh, "route_is_healthy", check)

    async def go():
        first = asyncio.ensure_future(dh.async_get_town_site(None, "https://www.a.gov/"))
        await asyncio.sleep(0.1)
        second = asyncio.ensure_future(dh.async_get_town_site(None, "https://www.b.gov/"))
        await asyncio.sleep(0.1)
        first.cancel()
        await asyncio.sleep(0.05)
        gate.set()
        results = await asyncio.wait_for(asyncio.gather(second, return_exceptions=True), 3)
        third = await asyncio.wait_for(
            asyncio.gather(dh.async_get_town_site(None, "https://www.c.gov/"), return_exceptions=True), 3
        )
        return results, third

    results, third = run(go())
    assert isinstance(results[0], httpx.ConnectTimeout) and isinstance(third[0], httpx.ConnectTimeout)
    assert dh.host_is_dead("https://www.b.gov/"), "the check finished for the caller that stayed"
    assert dh._inflight is None or dh._inflight.done()
