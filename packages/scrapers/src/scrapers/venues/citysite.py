"""Read a city website for venues and its event calendar (#3380, layer 4). Parsing only, no network.

CivicPlus sites share a standard layout: ``/Facilities`` lists facilities (name, address, detail page) and
``/calendar.aspx`` carries the city calendar with an iCalendar and an RSS subscription link. Any other platform is
recorded by name with the homepage's own calendar or events link.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from html import unescape
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

_CIVICPLUS_MARKERS = (
    "civicplus.com",
    "/imagerepository/",
    "/documentcenter",
    "civicengage",
    "/common/modules/",
    "cp-minicalendar",
)
_PLATFORMS = (
    ("revize", ("revize.com", "/revize/")),
    ("granicus_govaccess", ("granicus.com", "govaccess")),
    ("municode", ("municodeweb", "municode.com/webcontent", "library.municode")),
    ("wordpress", ("wp-content", "wp-includes")),
    ("squarespace", ("squarespace.com", "static1.squarespace")),
    ("wix", ("wixstatic.com", "wix.com")),
    ("godaddy", ("godaddysites", "img1.wsimg.com")),
    ("drupal", ("drupal-settings-json", "/sites/default/files")),
    ("joomla", ("/media/jui/", "joomla")),
)
_CAL_LINK = re.compile(r"calendar|events?\b|what'?s[- ]?on", re.IGNORECASE)


def detect_platform(html: str) -> str:
    low = html.lower()
    if any(m in low for m in _CIVICPLUS_MARKERS):
        return "civicplus"
    for name, marks in _PLATFORMS:
        if any(m in low for m in marks):
            return name
    return "unknown"


def homepage_calendar_link(html: str, base_url: str) -> str | None:
    """The homepage's own calendar or events link on the same site, or None."""
    soup = BeautifulSoup(html, "html.parser")
    host = (urlsplit(base_url).hostname or "").removeprefix("www.")
    best: tuple[int, str] | None = None
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        text = " ".join(a.get_text(" ").split())
        url = urljoin(base_url, href)
        if (urlsplit(url).hostname or "").removeprefix("www.") != host:
            continue
        path = urlsplit(url).path.lower()
        score = 0
        if re.search(r"calendar", path):
            score = 3
        elif re.search(r"event", path):
            score = 2
        elif _CAL_LINK.search(text) and len(text) < 40:
            score = 1
        if score and (best is None or score > best[0]):
            best = (score, url)
    return best[1] if best else None


@dataclass(frozen=True)
class Facility:
    name: str
    address: str | None
    page_url: str


def parse_facilities(html: str, base_url: str) -> list[Facility]:
    """Facilities on a CivicPlus ``/Facilities`` directory, one per ``div.facility`` (deduplicated by page URL)."""
    soup = BeautifulSoup(html, "html.parser")
    out: dict[str, Facility] = {}
    for div in soup.select("div.facility"):
        link = div.select_one("h2.facilityName a[href]") or div.select_one(
            "a[href*='/Facilities/Facility/Details']"
        )
        if not link:
            continue
        name = " ".join(unescape(link.get_text(" ")).split())
        if not name:
            continue
        street = div.select_one(".street-address")
        loc = div.select_one(".locality")
        zipc = div.select_one(".postal-code")
        parts = [
            " ".join(el.get_text(" ").split()).rstrip(",")
            for el in (street, loc, zipc)
            if el is not None and el.get_text(strip=True)
        ]
        url = urljoin(base_url, link["href"])
        out.setdefault(url, Facility(name, ", ".join(parts) or None, url))
    return list(out.values())


@dataclass(frozen=True)
class CalendarFeeds:
    ics_url: str | None
    rss_url: str | None

    @property
    def feed_url(self) -> str | None:
        return self.ics_url or self.rss_url


def parse_calendar_feeds(html: str, base_url: str) -> CalendarFeeds:
    """The iCalendar and RSS subscription links on a CivicPlus ``/calendar.aspx``."""
    soup = BeautifulSoup(html, "html.parser")
    ics = rss = None
    for a in soup.find_all("a", href=True):
        href = a["href"]
        low = href.lower()
        label = (a.get("aria-label") or "") + " " + a.get_text(" ")
        if ics is None and (
            "icalendar.aspx" in low
            or low.endswith(".ics")
            or "icalendar" in label.lower()
        ):
            ics = urljoin(base_url, href.split("#")[0])
        elif (
            rss is None
            and ("rssfeed.aspx" in low or "rss.aspx" in low)
            and "calendar" in (low + label.lower())
        ):
            rss = urljoin(base_url, href.split("#")[0])
    return CalendarFeeds(ics, rss)


def looks_like_ics(text: str) -> bool:
    return text.lstrip().startswith("BEGIN:VCALENDAR")


def looks_like_rss(text: str) -> bool:
    head = text.lstrip()[:400].lower()
    return (
        "<rss" in head
        or "<feed" in head
        or ("<?xml" in head and "<rss" in text[:2000].lower())
    )
