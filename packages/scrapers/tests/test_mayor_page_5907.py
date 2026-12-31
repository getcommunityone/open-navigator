"""The mayor from a page of their own (#5907). Every name and address here is made up."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import httpx
import pytest
from scrapers.officials import crawl, roster
from scrapers.officials import read_pages as rp
from scrapers.platforms.http import Blocked

HOME = "https://www.sampleton.org/"
NOW = datetime(2026, 12, 31, tzinfo=UTC)
MENU = '<div><a href="/government">Government</a></div>'


def _council(*members: str) -> str:
    return f"<html><body>{MENU}<h1>City Council</h1>" + "".join(f"<p>{m}</p>" for m in members) + "</body></html>"


COUNCIL = _council("Tom Reedy, Council President", "Cal Woods, Council Member", "Nan Tipton, Council Member")
MAYOR = """<html><head><title>Mayor | Sampleton, AL</title></head><body><ol><li>Home</li><li>Mayor</li></ol>
<h1>Mayor</h1><h2>Ann Leeds</h2><h2>Mayor, City of Sampleton</h2><p>Ann lives in Sampleton.</p><h2>Contact Us</h2></body></html>"""


def _page(body: str, heading: str = "Mayor") -> str:
    return f"<html><body><h1>{heading}</h1>{body}</body></html>"


def _mayor(html: str) -> str | None:
    found = roster.mayor_of_page(html, "Sampleton Heights")
    return found.name if found else None


@pytest.mark.parametrize(
    "body",
    [
        "<h2>Ann Leeds</h2><h2>Mayor, City of Sampleton Heights</h2>",
        "<p>Mayor Ann Leeds</p><p>Welcome to the city.</p>",
        "<p>Ann Leeds, Mayor</p>",
        "<h3>Mayor</h3><h3>Ann Leeds</h3><p>Mayor Leeds took office in 2024.</p>",
    ],
)
def test_the_ways_a_page_names_its_mayor(body):
    assert _mayor(_page(body)) == "Ann Leeds"
    assert _mayor(_page(body, "Office of the Mayor")) == "Ann Leeds"


@pytest.mark.parametrize(
    "body",
    [
        "<p>Vacant</p><p>Mayor</p>",
        "<p>Mayor Pro Tem Ann Leeds</p>",
        "<p>Ann Leeds</p><p>Mayor Pro Tem</p>",
        "<p>Ann Leeds</p><p>Assistant Mayor</p>",
        "<p>Former Mayor Ann Leeds</p>",
        "<h3>Mayor</h3><h3>Sampleton Heights</h3><p>Sampleton Heights is a city.</p>",
        "<h3>Mayor</h3><h3>Rose Garden</h3>",
        "<p>Mayor Ann Leeds</p><p>Tom Reedy, Mayor</p>",
        "<h2>Past Mayors</h2><p>Mayor Ann Leeds</p>",
    ],
    ids=["vacant", "pro tem", "pro tem under", "assistant", "former", "place name", "a stray line", "two names", "past mayors"],
)
def test_an_unclear_page_names_nobody(body):
    assert _mayor(_page(body)) is None


def test_another_page_that_mentions_the_mayor_is_not_the_mayors_page():
    for heading in ("News", "Mayor's Youth Council", "Mayor and Council", "Message from Mayor Leeds"):
        assert _mayor(_page("<p>Mayor Ann Leeds</p>", heading)) is None


def test_which_seats_are_the_mayors():
    assert roster.names_a_mayor(["Council Member", "Mayor"])
    assert not roster.names_a_mayor(["Mayor Pro Tem, District 5", "Vice Mayor", "Council President"])


class Site:
    def __init__(self, pages):
        self.pages, self.asked = pages, []

    async def get(self, url, **_):
        self.asked.append(url)
        page = self.pages.get(url, "<html><body><h1>Parks</h1></body></html>")
        if isinstance(page, Exception):
            raise page
        return httpx.Response(200, text=page, headers={"content-type": "text/html"}, request=httpx.Request("GET", url))


def test_a_government_page_already_open_is_used_again():
    government = '<a href="/council">City Council</a><a href="/mayor">Mayor</a>'
    site = Site({HOME: MENU, HOME + "government": government, HOME + "council": COUNCIL, HOME + "mayor": MAYOR})
    result = asyncio.run(crawl.read_place(crawl.Place("sampleton_0100000", "Sampleton", "AL", HOME, []), site, now=lambda: NOW))
    assert "Ann Leeds" in {p["full_name"] for p in result.people}
    assert site.asked == [HOME, HOME + "government", HOME + "council", HOME + "mayor"]


def _read(council: str, **pages):
    site = Site({HOME + "council": council, **{HOME + k: v for k, v in pages.items()}})
    place = crawl.Place("sampleton_0100000", "Sampleton", "AL", HOME, [(HOME + "council", "City Council")])
    result = asyncio.run(crawl.read_place(place, site, now=lambda: NOW))
    return {p["full_name"]: p["title"] for p in result.people if p["extractor"] == rp.ROSTER_EXTRACTOR}, site.asked, result


def test_a_council_with_no_mayor_leads_to_the_mayors_page():
    found, asked, result = _read(COUNCIL, government='<a href="/mayor">Mayor</a>', mayor=MAYOR)
    assert found["Ann Leeds"] == "Mayor" and len(found) == 4
    assert asked == [HOME + "council", HOME + "government", HOME + "mayor"]
    # Staging keeps a government's newest read only, so the mayor carries the council's read time.
    assert {p["fetched_at"] for p in result.people} == {NOW}
    assert all(set(p) == set(rp.COLUMNS) for p in result.people)


def test_a_council_page_that_names_the_mayor_asks_for_nothing_more():
    _, asked, _ = _read(_council("Ann Leeds, Mayor", "Tom Reedy, Council Member", "Cal Woods, Council Member"))
    assert asked == [HOME + "council"]


def test_a_refused_mayor_page_keeps_the_council():
    found, _, result = _read(COUNCIL, government='<a href="/mayor">Mayor</a>', mayor=Blocked("no"))
    assert len(found) == 3 and result.outcome == "members"
