"""PoliteClient: a 403 over the VPN gets one home-line retry per host (#3394). No network."""

from __future__ import annotations

import asyncio

import httpx
import pytest
from scrapers.platforms.http import Blocked, PoliteClient

ROBOTS = "User-agent: *\nAllow: /\n"


@pytest.fixture(autouse=True)
def _no_direct_hosts_file(monkeypatch):
    monkeypatch.setenv("SCRAPE_DIRECT_HOSTS_FILE", "off")


def _client(vpn_status: int, home_status: int | None):
    vpn_calls: list[str] = []
    home_calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        vpn_calls.append(str(request.url))
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text=ROBOTS)
        return httpx.Response(
            vpn_status, text="nope", headers={"content-type": "text/plain"}
        )

    async def home_line_get(url: str) -> httpx.Response:
        home_calls.append(url)
        if home_status is None:
            raise httpx.ConnectError("home line down")
        return httpx.Response(
            home_status,
            text="<html>City Hall</html>",
            headers={"content-type": "text/html"},
        )

    pc = PoliteClient(
        httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        min_interval_s=0,
        use_vpn_bypass=True,
        home_line_get=home_line_get,
    )
    return pc, vpn_calls, home_calls


def test_403_that_answers_from_the_home_line_is_used():
    pc, _, home = _client(403, 200)
    resp = asyncio.run(pc.get("https://cityofexample.gov/"))
    assert resp.status_code == 200
    assert home == ["https://cityofexample.gov/"]


def test_403_from_both_routes_stops_after_one_retry():
    pc, _, home = _client(403, 403)

    async def run():
        with pytest.raises(Blocked):
            await pc.get("https://cityofexample.gov/")
        with pytest.raises(Blocked):
            await pc.get("https://cityofexample.gov/facilities")

    asyncio.run(run())
    assert home == ["https://cityofexample.gov/"]  # once per host, never again


def test_429_is_never_retried_on_another_route():
    pc, _, home = _client(429, 200)
    with pytest.raises(Blocked):
        asyncio.run(pc.get("https://cityofexample.gov/"))
    assert home == []


def test_home_line_failure_keeps_the_block():
    pc, _, home = _client(403, None)
    with pytest.raises(Blocked):
        asyncio.run(pc.get("https://cityofexample.gov/"))
    assert len(home) == 1


def test_a_passed_client_without_home_line_get_never_retries():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text=ROBOTS)
        return httpx.Response(403, text="nope")

    pc = PoliteClient(
        httpx.AsyncClient(transport=httpx.MockTransport(handler)), min_interval_s=0
    )
    with pytest.raises(Blocked):
        asyncio.run(pc.get("https://cityofexample.gov/"))
