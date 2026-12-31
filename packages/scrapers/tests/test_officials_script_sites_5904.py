"""Council pages on websites built by scripts (#5904). Every name and address here is made up."""

from __future__ import annotations

import asyncio

import httpx
import pytest
from scrapers.discovery import meetings_playwright_fetch as browser
from scrapers.officials import roster
from scrapers.officials.crawl import Place, is_script_shell, read_place
from scrapers.platforms.http import PoliteClient

HOME = "https://sampleton.example/"
SHELL = "<html><head><title>City of Sampleton</title></head><body><app-root></app-root><noscript>Please turn on scripts</noscript>" \
        "<script src='main.js'></script></body></html>"
BUILT_HOME = "<html><body><div class='menu'><a href='/council'>ELECTED OFFICIALS</a><a href='/pages/youth-council'>Youth Council</a></div>" \
             "<p>Welcome</p></body></html>"
COUNCIL = """<html><head><title>City of Sampleton | Official Website</title></head><body>
<div class='menu-header'><a href='/council'>ELECTED OFFICIALS</a></div><div><a href='/pages/history'>History of Sampleton</a></div>
<div class='title'>GOVERNMENT | ELECTED OFFICIALS</div>
<div>Councilmember LaTanya T. Holt</div><div>Councilmember, District 1</div>
<div>Councilmember Kyle D. Reedy Sr.</div><div>Councilmember, District 2</div>
<div>Mayor Pro Tem Ann Leeds</div><div>Mayor Pro Tem, District 3</div>
<div>Tom Woods | Executive Assistant</div><div>To Mayor &amp; Council</div>
<h5>Sampleton City Hall</h5></body></html>"""
MEMBERS = {
    "LaTanya T. Holt": "Councilmember, District 1",
    "Kyle D. Reedy Sr.": "Councilmember, District 2",
    "Ann Leeds": "Mayor Pro Tem, District 3",
}


def _read(monkeypatch, *, status: int = 200, pages: dict | None = None):
    """Read the made-up town: plain requests get ``status`` and the shell, the browser gets ``pages``."""
    opened: list[tuple[str, str]] = []
    pages = pages if pages is not None else {HOME: (BUILT_HOME, ""), HOME + "council": (COUNCIL, "")}

    async def fake_browser(url, *, timeout_ms, user_agent=None):
        opened.append((url, user_agent))
        html, reason = pages[url]
        return html, reason, url

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(status, text=SHELL, headers={"content-type": "text/html"})

    monkeypatch.setattr(browser, "fetch_html_via_playwright", fake_browser)

    async def go():
        http = httpx.AsyncClient(transport=httpx.MockTransport(answer), follow_redirects=True)
        async with PoliteClient(http, min_interval_s=0.0, use_vpn_bypass=False) as client:
            return await read_place(Place("sampleton_0100001", "Sampleton", "AL", HOME, []), client)

    return asyncio.run(go()), opened


def test_a_script_built_site_is_read_in_a_browser_that_names_us(monkeypatch):
    result, opened = _read(monkeypatch)
    members = {p["full_name"]: p["title"] for p in result.people if p["extractor"] == "cms:governing_body_roster"}
    assert members == MEMBERS and result.outcome == "members"
    assert [u for u, _ in opened] == [HOME, HOME + "council"]
    assert all("open-navigator" in agent for _, agent in opened)


@pytest.mark.parametrize("status", [403, 429])
def test_a_refusal_is_never_retried_in_the_browser(monkeypatch, status):
    result, opened = _read(monkeypatch, status=status)
    assert opened == [] and result.outcome == "blocked" and not result.people


def test_a_bot_check_in_the_browser_stops_the_host(monkeypatch):
    result, opened = _read(monkeypatch, pages={HOME: (None, "blocked:challenge:just a moment")})
    assert result.outcome == "blocked" and len(opened) == 1


def test_a_browser_that_fails_is_an_error_not_an_empty_council(monkeypatch):
    result, _ = _read(monkeypatch, pages={HOME: (None, "playwright_not_installed")})
    assert result.outcome == "error"


def test_which_pages_are_shells():
    assert is_script_shell(SHELL)
    assert not is_script_shell(BUILT_HOME)
    assert not is_script_shell("<html><body><p>Closed today.</p></body></html>"), "no scripts: a short page is a short page"
    assert not is_script_shell("<html><body><script>1</script><p>" + "word " * 80 + "</p></body></html>")


def test_a_seat_in_front_of_the_name_takes_the_fuller_seat_below_it():
    assert {m.name: m.title for m in roster.governing_body_members(COUNCIL)} == MEMBERS


def test_a_titled_box_counts_only_on_a_page_without_headings():
    other = COUNCIL.replace("<div>Councilmember LaTanya", "<h1>Planning Commission</h1><div>Councilmember LaTanya")
    assert roster.governing_body_members(other) == []


def test_past_members_under_a_linked_heading_are_still_left_out():
    page = COUNCIL.replace("<h5>", "<h3><a href='/past'>Past Council Members</a></h3><div>Councilmember Cal Woods</div><div>Councilmember, District 9</div><h5>")
    assert {m.name: m.title for m in roster.governing_body_members(page)} == MEMBERS
