"""#3561: the website survey gives a 403 or a challenge page one retry from the home line, per host.

Owner rule (2026-12-08, AGENTS.md "Scraping"): a 403 over the VPN gets one home-line retry; a 403 or 429 there means
stop. A 429 is never retried from another address, guessed vendor probes get no retry, and Google/YouTube hosts never
use the home line. Both routes are mocked: no network.
"""

from __future__ import annotations

import asyncio

import httpx
import pytest
from core_lib.http import USER_AGENT
from scrapers.discovery import survey_meeting_sources as sms

_PAGE = "<html><head><title>Town Hall</title></head><body>" + "<a href='/x'>x</a>" * 20 + "</body></html>"


class _FakeTime:
    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def _html(status: int = 200, body: str = _PAGE) -> httpx.Response:
    return httpx.Response(status, headers={"content-type": "text/html"}, text=body)


class _Routes:
    """The VPN route (the Fetcher's client) and the home line (``_direct_get``), each a mocked handler."""

    def __init__(self, vpn, home) -> None:
        self.vpn_seen: list[str] = []
        self.home_seen: list[str] = []
        self.home_agents: list[str] = []
        self._vpn, self._home = vpn, home

    def vpn(self, req: httpx.Request) -> httpx.Response:
        self.vpn_seen.append(req.url.path)
        return self._vpn(req)

    def home(self, req: httpx.Request) -> httpx.Response:
        self.home_seen.append(req.url.path)
        self.home_agents.append(req.headers.get("user-agent", ""))
        return self._home(req)


def _fetcher(monkeypatch, routes: _Routes, *, home_line: bool = True) -> tuple[sms.Fetcher, _FakeTime]:
    monkeypatch.setattr(sms, "home_line_available", lambda: home_line)

    def fake_direct_client(**kwargs):
        assert kwargs.get("direct_egress") is True
        return httpx.AsyncClient(
            transport=httpx.MockTransport(routes.home), headers=kwargs.get("headers"), follow_redirects=True
        )

    monkeypatch.setattr(sms, "make_scrape_async_client", fake_direct_client)
    ft = _FakeTime()
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(routes.vpn), headers={"User-Agent": USER_AGENT}, follow_redirects=True
    )
    return sms.Fetcher(use_browser=False, client=client, clock=ft.clock, sleep=ft.sleep), ft


def _run(f: sms.Fetcher, *urls: str, probe: bool = False) -> list[sms.Page]:
    async def go():
        try:
            return [await f.fetch(u, probe=probe) for u in urls]
        finally:
            await f.close()

    return asyncio.run(go())


def test_403_over_the_vpn_is_read_from_the_home_line_and_the_host_stays_there(monkeypatch):
    routes = _Routes(vpn=lambda r: _html(403, "Forbidden"), home=lambda r: _html())
    f, ft = _fetcher(monkeypatch, routes)
    first, second = _run(f, "https://www.townofexample.gov/", "https://www.townofexample.gov/meetings")

    assert first.outcome == "ok" and first.status_code == 200
    assert second.outcome == "ok"
    # robots.txt and the first page over the VPN; the retry and every later page from the home line.
    assert routes.vpn_seen == ["/robots.txt", "/"]
    assert routes.home_seen == ["/", "/meetings"]
    assert set(routes.home_agents) == {USER_AGENT}
    assert ft.sleeps and min(ft.sleeps) >= sms.MIN_HOST_INTERVAL_S  # the retry waits the host's gap


def test_challenge_page_gets_the_retry_too(monkeypatch):
    wall = "<html><head><title>Just a moment...</title></head><body>Checking your browser</body></html>"
    routes = _Routes(vpn=lambda r: _html(200, wall) if r.url.path != "/robots.txt" else _html(404, ""),
                     home=lambda r: _html())
    f, _ = _fetcher(monkeypatch, routes)
    (page,) = _run(f, "https://www.cityofexample.gov/")
    assert page.outcome == "ok"
    assert routes.home_seen == ["/"]


@pytest.mark.parametrize("home_status", [403, 429])
def test_blocked_from_the_home_line_too_means_stop(monkeypatch, home_status):
    routes = _Routes(vpn=lambda r: _html(403, "Forbidden"), home=lambda r: _html(home_status, "no"))
    f, _ = _fetcher(monkeypatch, routes)
    first, second = _run(f, "https://www.cityofexample.gov/", "https://www.cityofexample.gov/agendas")

    assert first.outcome == "blocked" and first.reason == f"http_{home_status}"
    assert second.outcome == "blocked" and second.reason == "http_403"
    assert routes.home_seen == ["/"]  # one home-line try per host, never a second
    assert routes.vpn_seen == ["/robots.txt", "/", "/agendas"]


def test_429_is_never_retried_from_another_address(monkeypatch):
    routes = _Routes(vpn=lambda r: _html(429, "slow down"), home=lambda r: _html())
    f, _ = _fetcher(monkeypatch, routes)
    (page,) = _run(f, "https://www.cityofexample.gov/")
    assert page.outcome == "blocked" and page.reason == "http_429"
    assert routes.home_seen == []


def test_vendor_probe_gets_no_home_line_retry(monkeypatch):
    routes = _Routes(vpn=lambda r: _html(403, "Forbidden"), home=lambda r: _html())
    f, _ = _fetcher(monkeypatch, routes)
    (page,) = _run(f, "https://www.cityofexample.gov/portal", probe=True)
    assert page.outcome == "blocked"
    assert routes.home_seen == []


def test_no_home_line_no_retry(monkeypatch):
    routes = _Routes(vpn=lambda r: _html(403, "Forbidden"), home=lambda r: _html())
    f, _ = _fetcher(monkeypatch, routes, home_line=False)
    (page,) = _run(f, "https://www.cityofexample.gov/")
    assert page.outcome == "blocked"
    assert routes.home_seen == []


def test_youtube_hosts_never_use_the_home_line(monkeypatch):
    routes = _Routes(vpn=lambda r: _html(403, "Forbidden"), home=lambda r: _html())
    f, _ = _fetcher(monkeypatch, routes)
    # A non-government host: robots.txt is read first (403 there is parsed as a robots answer, not retried).
    monkeypatch.setattr(sms, "robots_allows", lambda *a, **k: True)
    (page,) = _run(f, "https://www.youtube.com/@cityofexample")
    assert page.outcome == "blocked"
    assert routes.home_seen == []


def test_home_line_available_needs_a_different_route(monkeypatch):
    from scrapers.discovery import scrape_http

    monkeypatch.delenv("SCRAPE_DIRECT_PROXY", raising=False)
    monkeypatch.setattr(scrape_http, "direct_egress_interface", lambda: None)
    assert scrape_http.home_line_available() is False
    monkeypatch.setattr(scrape_http, "direct_egress_interface", lambda: "eth0")
    assert scrape_http.home_line_available() is True
    monkeypatch.setattr(scrape_http, "direct_egress_interface", lambda: None)
    monkeypatch.setenv("SCRAPE_DIRECT_PROXY", "http://127.0.0.1:9")
    assert scrape_http.home_line_available() is True
