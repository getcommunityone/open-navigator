"""Venue calendar crawler (#3380): parse the saved /shows page, year inference, robots, ticket host."""

from __future__ import annotations

import asyncio
from datetime import date, time
from pathlib import Path

import httpx
import pytest
from scrapers.platforms.http import RobotsDisallowed
from scrapers.venues.crawl import read_venue
from scrapers.venues.dates import parse_time, resolve_yearless_date
from scrapers.venues.fetch import TicketHostRefused, VenueFetcher, is_ticket_host
from scrapers.venues.parse import parse_ics, parse_jsonld_events, parse_show_rows
from scrapers.venues.registry import load_venues, parse_pg_text_array

FIXTURE = Path(__file__).parent / "fixtures" / "venues" / "mercedes_benz_shows.html"
BASE = "https://www.mercedesbenzamphitheater.com/shows"
FETCHED = date(2026, 12, 12)


def test_parse_shows_page():
    events = parse_show_rows(FIXTURE.read_text(encoding="utf-8"), BASE, FETCHED)
    assert [e.title for e in events] == ["Chicago", "Jason Isbell and the 400 Unit"]
    first = events[0]
    assert (first.event_date, first.date_inferred) == (date(2027, 4, 1), True)
    assert first.gates_time == time(18, 0) and first.start_time == time(19, 0)
    assert first.ticket_url == "https://www.ticketmaster.com/event/200065426DA41716"
    assert first.source_url == "https://www.mercedesbenzamphitheater.com/shows/chicago"
    assert (
        events[1].event_date == date(2027, 5, 8)
        and events[1].subtitle == "and Drive-By Truckers"
    )


def test_fixture_has_no_event_jsonld():
    assert parse_jsonld_events(FIXTURE.read_text(encoding="utf-8"), BASE) == []


def test_year_inference_uses_weekday():
    # Apr 1 is a Thursday in 2027, not 2028 (a Saturday)
    assert resolve_yearless_date("Thu, Apr 1", FETCHED) == (date(2027, 4, 1), True)
    # No weekday: next occurrence on or after the fetch date
    assert resolve_yearless_date("Apr 1", FETCHED) == (date(2027, 4, 1), True)
    assert resolve_yearless_date("Dec 12", FETCHED) == (date(2026, 12, 12), True)
    assert resolve_yearless_date("Sat, Apr 1", FETCHED)[0] == date(2028, 4, 1)
    assert resolve_yearless_date("not a date", FETCHED) is None
    assert parse_time("Gates 6:00 PM") == time(18, 0) and parse_time(
        "12:30 am"
    ) == time(0, 30)


def test_jsonld_and_ics():
    html = '<script type="application/ld+json">{"@type":"MusicEvent","name":"X","startDate":"2027-03-05T19:30:00","url":"/e/x","offers":{"url":"https://t.example/x"}}</script>'
    (e,) = parse_jsonld_events(html, "https://v.example/")
    assert (e.event_date, e.start_time, e.date_inferred, e.source_url) == (
        date(2027, 3, 5),
        time(19, 30),
        False,
        "https://v.example/e/x",
    )
    ics = "BEGIN:VEVENT\r\nDTSTART:20270305T193000\r\nSUMMARY:Band\r\nEND:VEVENT"
    assert parse_ics(ics, "https://v.example/")[0].start_time == time(19, 30)


def test_seed_registry():
    (v,) = load_venues()
    assert (
        v.read_method == "page"
        and v.state_code == "AL"
        and "Benz Amphitheater" in v.name_variants
    )
    assert parse_pg_text_array('{"a","b c"}') == ("a", "b c")


def _client(robots: str, seen: list[str], status: int = 200):
    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(str(req.url))
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text=robots)
        return httpx.Response(
            status,
            text=FIXTURE.read_text(encoding="utf-8"),
            headers={"content-type": "text/html"},
        )

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def _fast(f: VenueFetcher) -> VenueFetcher:
    f._polite.min_interval_s = 0.0
    return f


def test_robots_refusal_fetches_no_page():
    seen: list[str] = []
    venue = load_venues()[0]

    async def run():
        async with _fast(
            VenueFetcher(_client("User-agent: *\nDisallow: /", seen))
        ) as f:
            await read_venue(f, venue, FETCHED)

    with pytest.raises(RobotsDisallowed):
        asyncio.run(run())
    assert seen == ["https://www.mercedesbenzamphitheater.com/robots.txt"]


def test_ticket_host_never_requested():
    seen: list[str] = []
    venue = load_venues()[0]

    async def run():
        async with _fast(VenueFetcher(_client("User-agent: *\nAllow: /", seen))) as f:
            events, method, _ = await read_venue(f, venue, FETCHED)
            with pytest.raises(TicketHostRefused):
                await f.get(events[0].ticket_url)
            return events, method

    events, method = asyncio.run(run())
    assert method == "page" and len(events) == 2
    assert not any("ticketmaster" in u for u in seen)
    assert is_ticket_host("https://www.ticketmaster.com/event/1")


def test_block_stops():
    from scrapers.platforms.http import Blocked

    seen: list[str] = []

    async def run():
        async with _fast(
            VenueFetcher(_client("User-agent: *\nAllow: /", seen, status=429))
        ) as f:
            await read_venue(f, load_venues()[0], FETCHED)

    with pytest.raises(Blocked):
        asyncio.run(run())
