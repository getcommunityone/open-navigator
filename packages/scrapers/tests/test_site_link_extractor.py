"""Unit tests for one-hop internal link extraction and expanded vendor detection."""

from __future__ import annotations

import asyncio

from scrapers.discovery.site_link_extractor import (
    extract_site_links,
    fetch_site_pages_and_extract,
)


def test_extracts_internal_meeting_pages_and_expanded_vendors():
    html = """
    <html><body>
      <nav>
        <a href="/agendas-minutes">Agendas &amp; Minutes</a>
        <a href="/city-council">City Council Meetings</a>
        <a href="/about-us">About Us</a>
        <a href="/parks.jpg">Parks Photo</a>
      </nav>
      <a href="https://example.civicclerk.com/web/home.aspx">CivicClerk Portal</a>
      <a href="https://example.swagit.com/videos/123">Watch Meeting</a>
      <a href="https://docs.example.gov/files/council-agenda-2026.pdf">Latest Council Agenda</a>
      <a href="https://vimeo.com/examplecity">City Vimeo</a>
      <a href="https://www.youtube.com/@ExampleCityGov">YouTube</a>
      <a href="https://other.gov/agendas">Other City Agendas</a>
    </body></html>
    """
    res = extract_site_links("https://example.gov/", html)

    assert "https://example.gov/agendas-minutes" in res["internal_meeting_pages"]
    assert "https://example.gov/city-council" in res["internal_meeting_pages"]
    # Off-host and non-meeting/asset links must not be queued as internal pages.
    assert "https://other.gov/agendas" not in res["internal_meeting_pages"]
    assert "https://example.gov/about-us" not in res["internal_meeting_pages"]
    assert "https://example.gov/parks.jpg" not in res["internal_meeting_pages"]

    vendors = {p["type"] for p in res["meeting_platforms"]}
    assert {"civicclerk", "swagit"}.issubset(vendors)

    agenda_vendors = {a["vendor"] for a in res["agenda_portals"]}
    assert {"civicclerk", "swagit", "pdf"}.issubset(agenda_vendors)

    assert any(v["platform"] == "vimeo" for v in res["other_video"])
    assert "https://www.youtube.com/@ExampleCityGov" in res["youtube_links"]


def test_follows_internal_page_and_records_errors_instead_of_swallowing():
    pages = {
        "https://city.gov": (
            200,
            '<a href="/meetings">Meetings</a><a href="/broken-agendas">Agendas & Minutes</a>',
            None,
        ),
        "https://city.gov/meetings": (
            200,
            (
                '<a href="https://city.granicus.com/ViewPublisher.php?view_id=1">Video Archive</a>'
                '<a href="https://www.youtube.com/channel/UC12345">YouTube Channel</a>'
            ),
            None,
        ),
        "https://city.gov/broken-agendas": (500, "", "HTTP 500"),
    }

    async def fake_fetch(url: str):
        return pages.get(url, (404, "", "HTTP 404"))

    res = asyncio.run(fetch_site_pages_and_extract("https://city.gov", fake_fetch, max_follow=3))

    assert "https://city.gov" in res["pages_fetched"]
    assert "https://city.gov/meetings" in res["pages_fetched"]
    assert any(p["type"] == "granicus" for p in res["meeting_platforms"])
    assert any(a["vendor"] == "granicus" for a in res["agenda_portals"])
    assert "https://www.youtube.com/channel/UC12345" in res["youtube_links"]
    assert len(res["errors"]) == 1
    assert res["errors"][0]["url"] == "https://city.gov/broken-agendas"
    assert "500" in res["errors"][0]["error"]


def test_stops_crawling_host_on_403():
    calls: list[str] = []

    async def fake_fetch(url: str):
        calls.append(url)
        if url == "https://city.gov":
            return (
                200,
                '<a href="/agendas">Agendas</a><a href="/minutes">Minutes</a><a href="/meetings">Meetings</a>',
                None,
            )
        return (403, "", "HTTP 403")

    res = asyncio.run(fetch_site_pages_and_extract("https://city.gov", fake_fetch, max_follow=4))

    # Homepage + first internal page that returned 403, then stops immediately.
    assert len(calls) == 2
    assert len(res["errors"]) == 1
    assert "403" in res["errors"][0]["error"]
