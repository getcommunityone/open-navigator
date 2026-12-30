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
        if req.url.host == "www.disallowed.org" and req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /AgendaCenter\n")
        if req.url.host == "www.limited.gov":
            if req.url.path == "/robots.txt":
                return httpx.Response(200, text="User-agent: *\nAllow: /\n")
            if req.url.path == "/AgendaCenter":
                return httpx.Response(429, headers={"content-type": "text/plain"}, text="slow down")
        return httpx.Response(404)

    ok_place = Place("ok_01", "OkCity", "AL", "city", "0100010", 50000, website_url="https://www.okcity.gov/")
    dis_place = Place("dis_01", "DisCity", "AL", "city", "0100011", 40000, website_url="https://www.disallowed.org/")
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


def _check(url: str, handler) -> tuple[vs.Outcome, list[str]]:
    asked: list[str] = []

    def record(req: httpx.Request) -> httpx.Response:
        asked.append(str(req.url))
        return handler(req)

    place = Place("p_01", "Example", "AL", "city", "0100010", 50000, website_url=url)

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(record)) as client:
            session = vs.Session(client=client, pacer=vs.Pacer(0.0), dns_pacer=vs.Pacer(0.0))
            return await vs.check_place(place, vs.VENDORS["civicplus_agenda_center"], session, vs.name_index([place]))

    return asyncio.run(run()), asked


def _page(req: httpx.Request) -> httpx.Response:
    if req.url.path == "/AgendaCenter":
        return httpx.Response(200, headers={"content-type": "text/html"}, text=AGENDA_CENTER_HTML)
    return httpx.Response(404)


def test_a_site_that_forwards_to_its_www_twin_is_followed_once() -> None:
    def handler(req):
        if req.url.host == "example.gov" and req.url.path == "/AgendaCenter":
            return httpx.Response(301, headers={"location": "https://www.example.gov/AgendaCenter"})
        return _page(req)

    outcome, asked = _check("https://example.gov", handler)
    assert (outcome.result, outcome.tenant) == ("found", "www.example.gov")
    assert asked.count("https://www.example.gov/AgendaCenter") == 1


def test_a_forward_anywhere_else_is_not_followed() -> None:
    for to in ("https://elsewhere.com/AgendaCenter", "https://www.example.gov/", "https://example.gov/AgendaCenter/", "/login", ""):
        outcome, asked = _check(
            "https://example.gov",
            lambda req, to=to: httpx.Response(302, headers={"location": to}) if req.url.path == "/AgendaCenter" else httpx.Response(404),
        )
        assert outcome.result == "none" and {httpx.URL(u).host for u in asked} == {"example.gov"}, to


def test_a_loop_between_twins_ends() -> None:
    def handler(req):
        other = "example.gov" if req.url.host.startswith("www.") else "www.example.gov"
        return httpx.Response(301, headers={"location": f"https://{other}/AgendaCenter"})

    outcome, asked = _check("https://example.gov", handler)
    assert outcome.result == "none" and len(asked) == 4  # robots.txt and the page, once for each host


def test_a_governments_own_robots_disallow_does_not_stop_the_read_but_its_long_delay_does() -> None:
    def rules(text):
        return lambda req: httpx.Response(200, text=text) if req.url.path == "/robots.txt" else _page(req)

    assert _check("https://example.gov", rules("User-agent: *\nDisallow: /"))[0].result == "found"
    assert _check("https://example.org", rules("User-agent: *\nDisallow: /"))[0].result == "none"
    assert _check("https://example.gov", rules("User-agent: *\nCrawl-delay: 600"))[0].result == "none"


def _check_with_home_line(vpn, home) -> tuple[vs.Outcome, list[str]]:
    asked: list[str] = []

    async def home_get(url):
        asked.append(url)
        return home(httpx.Request("GET", url))

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(vpn)) as client:
            session = vs.Session(client, vs.Pacer(0.0), vs.Pacer(0.0), home_line_get=home_get)
            place = Place("p_01", "Example", "AL", "city", "0100010", 50000, website_url="https://example.gov")
            return await vs.check_place(place, vs.VENDORS["civicplus_agenda_center"], session, vs.name_index([place]))

    return asyncio.run(run()), asked


def test_a_site_that_refuses_the_vpn_is_read_from_the_home_line() -> None:
    outcome, asked = _check_with_home_line(lambda _req: httpx.Response(403), _page)
    assert outcome.result == "found"
    assert asked == ["https://example.gov/robots.txt", "https://example.gov/AgendaCenter"]


def test_a_second_refusal_from_the_home_line_stops() -> None:
    outcome, asked = _check_with_home_line(lambda _req: httpx.Response(403), lambda _req: httpx.Response(403))
    assert outcome.result == "blocked" and len(asked) == 1


def test_too_many_requests_is_never_retried() -> None:
    outcome, asked = _check_with_home_line(lambda _req: httpx.Response(429), _page)
    assert outcome.result == "blocked" and asked == []
