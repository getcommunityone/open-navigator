"""#5779: Discover gives a town's own site its one home-line retry after a 403 or a bot check over the VPN.

No network: every GET is a fake."""

from __future__ import annotations

import asyncio

import httpx
import pytest
from scrapers.discovery import dead_hosts as dh
from scrapers.discovery import scrape_http as sh
from scrapers.discovery import survey_meeting_sources as sms
from scrapers.discovery.platform_detector import detect_platform
from scrapers.youtube.youtube_channel_discovery import YouTubeChannelDiscovery

TOWN = "https://www.sampleton.org/1213/City-Council"
PAGE = "<html><head><title>City Council</title></head><body>" + "<p>Council members and meetings</p>" * 40 + "</body></html>"
CHALLENGE = "<html><head><title>Just a moment...</title></head><body>cf-chl</body></html>"


def _resp(status: int, text: str = PAGE) -> httpx.Response:
    return httpx.Response(status, text=text, headers={"content-type": "text/html"}, request=httpx.Request("GET", TOWN))


class Routes:
    """What the VPN route and the home line answer, and how often each was asked."""

    def __init__(self, monkeypatch, vpn, home, *, available: bool = True, saved: bool = False) -> None:
        self.vpn: list[str] = []
        self.home: list[str] = []
        self.remembered: list[str] = []

        async def vpn_get(client, url, **kw):
            self.vpn.append(url)
            return vpn

        async def home_get(client, url, kwargs):
            self.home.append(url)
            if isinstance(home, Exception):
                raise home
            return home

        monkeypatch.setattr(dh, "async_get_with_vpn_bypass", vpn_get)
        monkeypatch.setattr(dh, "_direct_get", home_get)
        monkeypatch.setattr(dh, "home_line_available", lambda: available)
        monkeypatch.setattr(dh, "prefers_direct", lambda url: saved)
        monkeypatch.setattr(dh, "remember_direct_host", self.remembered.append)
        monkeypatch.setattr(dh, "HOME_LINE_PAUSE_SECONDS", 0.0)


@pytest.fixture(autouse=True)
def fresh():
    dh.reset_dead_hosts()
    yield
    dh.reset_dead_hosts()


def _get(url: str = TOWN) -> httpx.Response:
    return asyncio.run(dh.async_get_town_site(None, url))


@pytest.mark.parametrize("refusal", [_resp(403, "Forbidden"), _resp(200, CHALLENGE)])
def test_a_refusal_over_the_vpn_is_tried_once_from_the_home_line(monkeypatch, refusal):
    net = Routes(monkeypatch, refusal, _resp(200))
    assert "Council members" in _get().text
    assert net.home == [TOWN]
    assert net.remembered == [TOWN], "the rest of the site is read from the home line"


def test_a_second_refusal_stops(monkeypatch):
    net = Routes(monkeypatch, _resp(403, "Forbidden"), _resp(403, "Forbidden"))
    assert _get().status_code == 403
    assert _get("https://www.sampleton.org/search?q=youtube").status_code == 403
    assert len(net.home) == 1, "once per host, not once per page"
    assert net.remembered == []


def test_a_failed_home_line_keeps_the_refusal(monkeypatch):
    Routes(monkeypatch, _resp(403, "Forbidden"), httpx.ConnectTimeout("t"))
    assert _get().status_code == 403


@pytest.mark.parametrize(
    "vpn, kw, url",
    [
        (_resp(429, "slow down"), {}, TOWN),
        (_resp(200), {}, TOWN),
        (_resp(404, "gone"), {}, TOWN),
        (_resp(403, "Forbidden"), {"available": False}, TOWN),
        (_resp(403, "Forbidden"), {"saved": True}, TOWN),  # the home line was already the first route
        (_resp(403, "Forbidden"), {}, "https://www.youtube.com/@sampleton"),
        (_resp(403, "Forbidden"), {}, "https://www.google.com/search?q=x"),
        (_resp(403, "Forbidden"), {}, "https://sampleton.granicus.com/ViewPublisher.php"),
    ],
)
def test_nothing_else_reaches_the_home_line(monkeypatch, vpn, kw, url):
    net = Routes(monkeypatch, vpn, _resp(200), **kw)
    assert _get(url).status_code == vpn.status_code
    assert net.home == []


def test_retry_blocked_reads_only_sites_blocked_before_the_retry_shipped():
    sql, params = sms.selection_sql(["municipality"], ["AL"], resurvey=False, retry_blocked=True)
    assert "m.website_status = 'blocked'" in sql and "m.surveyed_at < %s::date" in sql
    assert "NOT EXISTS" not in sql
    assert sms.HOME_LINE_RETRY_SINCE == "2026-12-15" and sms.HOME_LINE_RETRY_SINCE in params


def test_retry_blocked_does_not_mix_with_the_other_selections():
    for other in (["--retry-failed"], ["--resurvey"], ["--reread-none-before", "2026-12-15"], ["--links-only"]):
        with pytest.raises(SystemExit):
            sms.main(["--types", "municipality", "--retry-blocked", *other])
    with pytest.raises(SystemExit):
        sms.main(["--retry-blocked"])


def test_a_citys_own_calendar_is_not_legistar():
    html = """<a href="/AgendaCenter">Agendas</a><a href="/calendar.aspx?CID=14">Calendar</a>
    <a href="/Calendar.aspx?EID=355&month=12&year=2026&day=8&calType=0">Parks Board</a>"""
    links = YouTubeChannelDiscovery.extract_meeting_platform_links(html, "https://www.sampleton.org")
    assert [p for p, _ in links] == ["civicplus_agenda_center"]
    assert detect_platform("https://www.sampleton.org/Calendar.aspx") != "legistar"


def test_a_real_legistar_calendar_still_is():
    assert detect_platform("https://chicago.legistar.com/Calendar.aspx") == "legistar"


@pytest.mark.parametrize("status, kept", [(200, [TOWN]), (403, [])])
def test_a_site_that_cuts_the_vpn_off_is_read_from_the_home_line_from_then_on(monkeypatch, status, kept):
    """mtnbrook.org: the VPN connection ends with an empty ConnectError after 13 seconds, on every page."""
    from scrapers.net import direct

    remembered: list[str] = []

    async def cut_off(client, url, **kw):
        raise httpx.ConnectError("")

    monkeypatch.setattr(sh, "_async_get_with_vpn_bypass", cut_off)
    monkeypatch.setattr(direct, "_retry_direct", lambda client, url, kw, exc: _resp(status))
    monkeypatch.setattr(sh, "remember_direct_host", remembered.append)
    assert asyncio.run(sh.async_get_with_vpn_bypass(None, TOWN)).status_code == status
    assert remembered == kept
