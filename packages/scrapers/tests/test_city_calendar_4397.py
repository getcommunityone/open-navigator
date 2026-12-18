"""City event calendar reader (#4397): the saved copy of liveplaytuscaloosa.com/city-events/ (calendar widget data stripped)."""

from __future__ import annotations

from datetime import date, time
from pathlib import Path

from scrapers.venues.city_calendar import (
    classify_entry,
    load_calendars,
    parse_city_cards,
    parse_date_range,
    parse_widget_events,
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


# --- the calendar widget (#4426): a saved copy of a few of its ~700 entries, the widget twice (grid and list) ---
WIDGET = Path(__file__).parent / "fixtures" / "venues" / "liveplay_calendar_widget.html"
FETCHED_ON = date(2026, 12, 17)


def widget():
    return parse_widget_events(WIDGET.read_text(encoding="utf-8"), BASE, FETCHED_ON)


def test_widget_twice_on_the_page_counts_each_entry_once():
    ev = widget()
    assert len(ev) == 13
    assert len({e.source_event_key for e in ev}) == 13


def test_kept_and_dropped_with_reasons():
    by_title = {}
    for e in widget():
        by_title.setdefault(e.title, e)
    assert by_title["Alabama Shakes"].kept
    assert by_title["Juneteenth Parade"].kept
    assert by_title["Operation Iron Ruck"].kept
    assert by_title["Government Plaza Reserved"].drop_reason == "reservation_or_rental"
    assert (
        by_title["CLOSED DUE TO WEATHER - Holidays on the Plaza"].drop_reason
        == "closure_or_cancellation"
    )
    assert by_title["Worship in the Park"].drop_reason == "religious_service"


def test_recurring_series_kept_near_and_dropped_beyond_a_year():
    ev = widget()
    market = [e for e in ev if e.title.startswith("Tuscaloosa Farmers Market")]
    near = [e for e in market if e.event_date.year == 2026]
    far = [e for e in market if e.event_date.year == 2033]
    assert near and all(e.kept for e in near)
    assert far and all(e.drop_reason == "recurrence_beyond_horizon" for e in far)
    assert near[0].start_time == time(15, 0)  # the Tuesday market, '3pm-7pm'


def test_live_at_the_plaza_keeps_its_real_date_and_all_day_end_is_exclusive():
    e = next(e for e in widget() if e.title == "Live at the Plaza")
    assert (e.event_date, e.event_end_date, e.kept) == (date(2026, 6, 5), None, True)
    assert e.location_text.startswith("Government Plaza")


def test_show_time_is_the_start_time_not_the_gates():
    e = next(e for e in widget() if e.title == "Alabama Shakes")
    assert e.start_time == time(19, 30)


def test_classifier_leaves_out_what_it_cannot_classify_and_political_events():
    d = date(2026, 12, 17)
    assert classify_entry("Staff meeting", "Room 4", d, 1, d) == "unclassified"
    assert (
        classify_entry("Meet the candidates", "Candidate forum, free event", d, 1, d)
        == "political_event"
    )
    assert classify_entry("Bible study", "Free event", d, 1, d) == "religious_service"
    assert (
        classify_entry("Spring Festival", "Hosted by First Baptist Church", d, 1, d)
        == "religious_service"
    )
    assert classify_entry("Spring Festival", "Free event", d, 1, d) is None
