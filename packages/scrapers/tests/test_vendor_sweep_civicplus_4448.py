"""Unit tests for the CivicPlus Agenda Center vendor sweep (#4448)."""

from __future__ import annotations

import asyncio

import httpx

from scrapers.discovery import vendor_sweep as vs
from scrapers.discovery.municode_sweep import Place

AGENDA_CENTER_HTML = """
<html><head><title>Agenda Center • City of Example</title></head><body>
  <table class="cat-listing">
    <tr class="catAgendaRow">
      <td><a href="/AgendaCenter/ViewFile/Agenda/_12152026-412">Dec 15, 2026 Agenda</a></td>
      <td><a href="/AgendaCenter/ViewFile/Minutes/_12152026-412">Minutes</a></td>
    </tr>
  </table>
  <footer>Powered by CivicPlus</footer>
</body></html>
"""

SOFT_404_HTML = """
<html><head><title>Page Not Found • City of Example</title></head><body>
  <h1>404 - Page Not Found</h1>
  <p>We could not find /AgendaCenter on this WordPress site.</p>
</body></html>
"""


def test_civicplus_guesses_extracts_host_and_skips_social() -> None:
    p = Place("ex_01", "Example", "AL", "city", "0100001", 10000, website_url="https://www.cityofexample.gov/home")
    assert [(g.host, g.kind) for g in vs.civicplus_guesses(p)] == [("www.cityofexample.gov", "exact")]
    fb = Place("fb_01", "FbTown", "AL", "town", "0100002", 500, website_url="https://www.facebook.com/fbtown")
    assert vs.civicplus_guesses(fb) == []
    empty = Place("no_01", "NoSite", "AL", "town", "0100003", 500, website_url=None)
    assert vs.civicplus_guesses(empty) == []
    bad = Place("bad_01", "BadUrl", "AL", "town", "0100004", 500, website_url="https://[::1")
    assert vs.civicplus_guesses(bad) == []
    sub_yt = Place("yt_01", "YtSub", "AL", "town", "0100005", 500, website_url="https://m.youtube.com/c/example")
    assert vs.civicplus_guesses(sub_yt) == []


def test_civicplus_read_accepts_marker_and_rejects_soft_404() -> None:
    ok = httpx.Response(200, text=AGENDA_CENTER_HTML)
    text = vs.civicplus_read(ok)
    assert text is not None
    assert "Dec 15, 2026 Agenda" in text
    assert vs.civicplus_read(httpx.Response(200, text=SOFT_404_HTML)) is None
    assert vs.civicplus_read(httpx.Response(404, text="missing")) is None
    assert vs.civicplus_read(httpx.Response(302, headers={"location": "/"})) is None


def test_civicplus_vendor_registered_and_honors_robots_and_429() -> None:
    vendor = vs.VENDORS["civicplus_agenda_center"]
    assert vendor.found_on == "civicplus_agenda_center_sweep"
    assert vendor.robots_per_host is True
    assert vendor.portal_url("www.cityofexample.gov") == "https://www.cityofexample.gov/AgendaCenter"

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "www.okcity.gov":
            if req.url.path == "/robots.txt":
                return httpx.Response(200, text="User-agent: *\nAllow: /\n")
            if req.url.path == "/AgendaCenter":
                return httpx.Response(200, headers={"content-type": "text/html"}, text=AGENDA_CENTER_HTML)
        if req.url.host == "www.disallowed.gov" and req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /AgendaCenter\n")
        if req.url.host == "www.limited.gov":
            if req.url.path == "/robots.txt":
                return httpx.Response(200, text="User-agent: *\nAllow: /\n")
            if req.url.path == "/AgendaCenter":
                return httpx.Response(429, headers={"content-type": "text/plain"}, text="slow down")
        return httpx.Response(404)

    ok_place = Place("ok_01", "OkCity", "AL", "city", "0100010", 50000, website_url="https://www.okcity.gov/")
    dis_place = Place("dis_01", "DisCity", "AL", "city", "0100011", 40000, website_url="https://www.disallowed.gov/")
    lim_place = Place("lim_01", "LimCity", "AL", "city", "0100012", 30000, website_url="https://www.limited.gov/")

    async def run_all():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            session = vs.Session(client=client, pacer=vs.Pacer(0.0), dns_pacer=vs.Pacer(0.0))
            index = vs.name_index([ok_place, dis_place, lim_place])
            o_ok = await vs.check_place(ok_place, vendor, session, index)
            o_dis = await vs.check_place(dis_place, vendor, session, index)
            o_lim = await vs.check_place(lim_place, vendor, session, index)
            return o_ok, o_dis, o_lim

    o_ok, o_dis, o_lim = asyncio.run(run_all())
    assert o_ok.result == "found"
    assert o_ok.tenant == "www.okcity.gov"
    assert o_dis.result == "none"
    assert o_lim.result == "blocked"
