"""City event calendar reader (#4397): the saved copy of liveplaytuscaloosa.com/city-events/ (calendar widget data stripped)."""

from __future__ import annotations

from datetime import date, time
from pathlib import Path

from scrapers.venues.city_calendar import (
    load_calendars,
    parse_city_cards,
    parse_date_range,
)

FIXTURE = Path(__file__).parent / "fixtures" / "venues" / "liveplay_city_events.html"
BASE = "https://liveplaytuscaloosa.com/city-events/"


def events():
    return {
        e.title: e for e in parse_city_cards(FIXTURE.read_text(encoding="utf-8"), BASE)
    }


def test_five_dated_events_and_undated_cards_skipped():
    ev = events()
    assert list(ev) == [
        "Holidays on the Plaza",
        "Chicago",
        "Druid City Arts Festival",
        "Tuscaloosa Mayor's Cup 5K for Pre-K",
        "Jason Isbell and the 400 Unit and Drive-By Truckers",
    ]  # 'Every Saturday' and 'Every Friday in May and June' print no calendar date


def test_range_is_kept():
    h = events()["Holidays on the Plaza"]
    assert (h.event_date, h.event_end_date, h.start_time) == (
        date(2026, 11, 23),
        date(2027, 1, 3),
        None,
    )
    assert (
        h.source_url
        == "https://liveplaytuscaloosa.com/city-events/holidays-on-the-plaza/"
    )
    assert h.ticket_url is None


def test_yearless_first_date_takes_the_next_year_and_stray_end_time_dropped():
    d = events()["Druid City Arts Festival"]
    assert (d.event_date, d.event_end_date) == (date(2027, 4, 10), date(2027, 4, 11))
    assert d.start_time == time(10, 0)


def test_ticket_card_links_to_the_venue_page_and_keeps_that_as_key():
    c = events()["Chicago"]
    assert (c.event_date, c.event_end_date, c.start_time) == (
        date(2027, 4, 1),
        None,
        time(19, 0),
    )
    assert (
        c.ticket_url
        == c.linked_url
        == "https://www.mercedesbenzamphitheater.com/shows/chicago"
    )
    assert c.source_url == BASE
    assert c.source_event_key == "chicago"
    assert events()[
        "Jason Isbell and the 400 Unit and Drive-By Truckers"
    ].start_time == time(19, 0)


def test_date_range_edge_cases():
    assert parse_date_range("Every Saturday 7:00AM - 12:00PM") is None
    assert parse_date_range("Saturday, April 10 and Sunday") is None
    assert parse_date_range("Saturday, April 24, 2027 8:00AM") == (
        date(2027, 4, 24),
        None,
    )


def test_registry_seed_loads():
    cals = load_calendars()
    assert cals[0].city_calendar_id == "liveplay_tuscaloosa"
    assert cals[0].jurisdiction_id == "tuscaloosa_0177256"
