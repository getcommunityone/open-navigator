"""#2555: the state-directory crawler retries once from the home line when the VPN can't reach a host."""

from __future__ import annotations

import asyncio

import httpx
from scrapers.state_directories.crawl import Fetcher, HostThrottle

PAGE = "<html><body><a href='/towns'>Towns</a> city and town websites</body></html>"
BOT = "<html><title>Just a moment...</title><body>Checking your browser</body></html>"


def _fetcher(vpn_handler, home_handler) -> Fetcher:
    vpn = httpx.AsyncClient(transport=httpx.MockTransport(vpn_handler))
    f = Fetcher(vpn, HostThrottle(min_interval=0))
    home = httpx.Client(transport=httpx.MockTransport(home_handler))
    f._direct = lambda: home  # type: ignore[method-assign]
    return f


def _ok(text: str):
    return lambda req: httpx.Response(200, text=text, headers={"content-type": "text/html"})


def _robots_none(handler):
    def h(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return handler(req)

    return h


def test_dropped_connection_over_the_vpn_is_retried_from_the_home_line():
    def vpn(req):
        raise httpx.ConnectError("reset by peer")

    f = _fetcher(vpn, _robots_none(_ok(PAGE)))
    outcome, _ = asyncio.run(f.fetch("https://www.example.gov/cities"))
    assert outcome == "ok"
    assert f.direct_hosts == {"www.example.gov"}


def test_bot_check_over_the_vpn_gets_one_plain_request_from_the_home_line():
    f = _fetcher(_robots_none(_ok(BOT)), _robots_none(_ok(PAGE)))
    outcome, _ = asyncio.run(f.fetch("https://www.example.gov/cities"))
    assert outcome == "ok"


def test_bot_check_on_the_home_line_too_means_stop():
    f = _fetcher(_robots_none(_ok(BOT)), _robots_none(_ok(BOT)))
    outcome, reason = asyncio.run(f.fetch("https://www.example.gov/cities"))
    assert (outcome, reason) == ("blocked", "bot-check")


def test_google_hosts_never_use_the_home_line():
    def vpn(req):
        raise httpx.ConnectError("reset by peer")

    called = []

    def home(req):
        called.append(req.url)
        return httpx.Response(200, text=PAGE, headers={"content-type": "text/html"})

    f = _fetcher(vpn, home)
    outcome, _ = asyncio.run(f.fetch("https://www.youtube.com/@somecity"))
    assert outcome == "error"
    assert called == []
