"""The state-directory crawler's one home-line retry on a 403 (owner rule, 2026-12-08). No network."""

from __future__ import annotations

import asyncio

import httpx
from scrapers.state_directories.crawl import Fetcher, HostThrottle

PAGE = "<html><body><a href='/counties'>Counties</a></body></html>"


def _vpn(status_by_path: dict[str, int]) -> httpx.AsyncClient:
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(status_by_path.get(req.url.path, 403), text="nope")

    return httpx.AsyncClient(
        transport=httpx.MockTransport(handler), headers={"User-Agent": "open-navigator"}
    )


def _home(status: int, calls: list[str]) -> httpx.Client:
    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(req.url.path)
        if req.url.path == "/robots.txt":
            return httpx.Response(status, text="User-agent: *\nDisallow: /admin\n")
        return httpx.Response(status, text=PAGE, headers={"content-type": "text/html"})

    return httpx.Client(transport=httpx.MockTransport(handler))


def _fetcher(vpn: httpx.AsyncClient, home: httpx.Client) -> Fetcher:
    f = Fetcher(vpn, HostThrottle(min_interval=0))
    f._direct_client = home
    return f


def test_403_over_vpn_then_200_from_home_line_is_served_and_the_host_stays_direct():
    calls: list[str] = []
    f = _fetcher(_vpn({}), _home(200, calls))
    outcome, resp = asyncio.run(f.fetch("https://dos.example.gov/dir"))
    assert outcome == "ok" and isinstance(resp, httpx.Response)
    assert set(f.direct_hosts) == {"dos.example.gov"} and not f.blocked
    outcome2, _ = asyncio.run(f.fetch("https://dos.example.gov/counties"))
    assert outcome2 == "ok" and calls.count("/counties") == 1


def test_403_on_both_lines_stops_the_host():
    f = _fetcher(_vpn({}), _home(403, []))
    outcome, reason = asyncio.run(f.fetch("https://sos.example.gov/dir"))
    assert outcome == "blocked" and "403" in str(reason)
    assert "sos.example.gov" not in f.direct_hosts


def test_google_hosts_never_retry_off_vpn():
    calls: list[str] = []
    f = _fetcher(_vpn({}), _home(200, calls))
    outcome, _ = asyncio.run(f.fetch("https://www.google.com/x"))
    assert outcome == "blocked" and calls == []
