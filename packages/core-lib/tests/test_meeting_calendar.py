"""The add-to-calendar builder (#2297): time zones, a date across a DST change, the all-day fallback, no venue."""

from __future__ import annotations

from datetime import date, datetime, time, timezone
from urllib.parse import parse_qs, urlparse

import pytest
from core_lib.meeting_calendar import (
    END_TIME_NOTE,
    MeetingCalendarEvent,
    build_ics,
    google_calendar_url,
    meeting_time_zone,
    outlook_calendar_url,
    parse_meeting_time,
    state_time_zone,
    time_zone_hint,
)

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)


def _lines(ics: str) -> list[str]:
    assert ics.endswith("\r\n")
    unfolded = ics.replace("\r\n ", "")
    return unfolded.split("\r\n")[:-1]


def _event(**kw) -> MeetingCalendarEvent:
    base = {
        "meeting_id": "a" * 32,
        "meeting_date": date(2027, 1, 12),
        "title": "Tuscaloosa City Council: Regular meeting",
        "start_time": time(18, 0),
        "time_zone": "America/Chicago",
        "location": "City Hall, 2201 University Blvd",
        "source_url": "https://example.gov/agenda/1",
    }
    base.update(kw)
    return MeetingCalendarEvent(**base)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("6:00 PM", time(18, 0)),
        ("6 p.m.", time(18, 0)),
        ("6:30pm CST", time(18, 30)),
        ("12:00 PM", time(12, 0)),
        ("12:15 a.m.", time(0, 15)),
        ("Noon", time(12, 0)),
        ("18:30", time(18, 30)),
        ("09:00:00", time(9, 0)),
        ("TBD", None),
        ("", None),
        (None, None),
        ("13:00 pm", None),
        ("25:00", None),
        ("after the work session", None),
        ("7:00", None),
        ("10:00", None),
        ("12:00", None),
        ("6:00 to 8:00 PM", None),
        ("6 - 8 PM", None),
        ("6:00 PM - 8:00 PM", time(18, 0)),
    ],
)
def test_parse_meeting_time_reads_only_a_clear_start(text, expected) -> None:
    assert parse_meeting_time(text) == expected


def test_state_time_zone_only_for_single_zone_states() -> None:
    assert state_time_zone("AL") == "America/Chicago"
    assert state_time_zone("ny") == "America/New_York"
    assert state_time_zone("HI") == "Pacific/Honolulu"
    for split in ("TX", "FL", "IN", "KY", "TN", "MI", "OR", "ID", "NV", "AZ", "AK"):
        assert state_time_zone(split) is None
    assert state_time_zone(None) is None and state_time_zone("ZZ") is None


def test_timed_event_uses_tzid_with_a_vtimezone_and_two_hour_estimate() -> None:
    lines = _lines(build_ics(_event(), now=NOW))
    assert "DTSTART;TZID=America/Chicago:20270112T180000" in lines
    assert "DTEND;TZID=America/Chicago:20270112T200000" in lines
    assert "BEGIN:VTIMEZONE" in lines and "TZID:America/Chicago" in lines
    assert "UID:meeting-" + "a" * 32 + "@open-navigator" in lines
    assert "DTSTAMP:20261215T120000Z" in lines
    assert "LOCATION:City Hall\\, 2201 University Blvd" in lines
    assert "URL:https://example.gov/agenda/1" in lines
    desc = next(line for line in lines if line.startswith("DESCRIPTION:"))
    assert "estimate" in desc


def test_vtimezone_carries_both_us_dst_changes() -> None:
    lines = _lines(
        build_ics(
            _event(meeting_date=date(2026, 3, 8), start_time=time(19, 0)), now=NOW
        )
    )
    # 2026: DST starts Sunday March 8 at 02:00 local, ends Sunday November 1 at 02:00 local.
    i = lines.index("BEGIN:DAYLIGHT")
    assert lines[i + 1 : i + 4] == [
        "DTSTART:20260308T020000",
        "TZOFFSETFROM:-0600",
        "TZOFFSETTO:-0500",
    ]
    j = lines.index("BEGIN:STANDARD")
    assert lines[j + 1 : j + 4] == [
        "DTSTART:20261101T020000",
        "TZOFFSETFROM:-0500",
        "TZOFFSETTO:-0600",
    ]
    # The meeting is on the DST day itself, evening: 19:00 local is CDT.
    assert "DTSTART;TZID=America/Chicago:20260308T190000" in lines


def test_meeting_across_dst_end_keeps_two_clock_hours() -> None:
    ev = _event(
        meeting_date=date(2026, 10, 31),
        start_time=time(23, 30),
        time_zone="America/New_York",
    )
    assert ev.ends_at().replace(tzinfo=None) == datetime(2026, 11, 1, 1, 30)  # noqa: DTZ001 - wall clock
    assert "DTEND;TZID=America/New_York:20261101T013000" in _lines(
        build_ics(ev, now=NOW)
    )


def test_zone_without_dst_has_one_standard_block() -> None:
    lines = _lines(build_ics(_event(time_zone="Pacific/Honolulu"), now=NOW))
    assert lines.count("BEGIN:STANDARD") == 1 and "BEGIN:DAYLIGHT" not in lines
    assert "TZOFFSETTO:-1000" in lines


def test_date_only_is_all_day_never_a_made_up_time() -> None:
    ev = _event(start_time=None)
    lines = _lines(build_ics(ev, now=NOW))
    assert (
        "DTSTART;VALUE=DATE:20270112" in lines and "DTEND;VALUE=DATE:20270113" in lines
    )
    assert "BEGIN:VTIMEZONE" not in lines
    assert not any(END_TIME_NOTE in line for line in lines)
    g = parse_qs(urlparse(google_calendar_url(ev)).query)
    assert g["dates"] == ["20270112/20270113"] and "ctz" not in g
    o = parse_qs(urlparse(outlook_calendar_url(ev)).query)
    assert (
        o["allday"] == ["true"]
        and o["startdt"] == ["2027-01-12"]
        and o["enddt"] == ["2027-01-13"]
    )


def test_split_state_gets_floating_time() -> None:
    ev = _event(time_zone=None)
    lines = _lines(build_ics(ev, now=NOW))
    assert "DTSTART:20270112T180000" in lines and "BEGIN:VTIMEZONE" not in lines
    o = parse_qs(urlparse(outlook_calendar_url(ev)).query)
    assert o["startdt"] == ["2027-01-12T18:00:00"]


def test_missing_location_is_left_out() -> None:
    ev = _event(location=None)
    assert not any(
        line.startswith("LOCATION") for line in _lines(build_ics(ev, now=NOW))
    )
    assert "location" not in parse_qs(urlparse(google_calendar_url(ev)).query)
    assert "location" not in parse_qs(urlparse(outlook_calendar_url(ev)).query)


def test_google_and_outlook_carry_the_same_fields() -> None:
    ev = _event()
    g = parse_qs(urlparse(google_calendar_url(ev)).query)
    assert g["text"] == [ev.title] and g["dates"] == ["20270112T180000/20270112T200000"]
    assert g["ctz"] == ["America/Chicago"] and g["location"] == [ev.location]
    assert "https://example.gov/agenda/1" in g["details"][0]
    o = parse_qs(urlparse(outlook_calendar_url(ev)).query)
    assert o["startdt"] == ["2027-01-12T18:00:00-06:00"] and o["enddt"] == [
        "2027-01-12T20:00:00-06:00"
    ]
    assert o["subject"] == [ev.title] and o["allday"] == ["false"]


def test_long_lines_fold_at_75_octets_and_text_is_escaped() -> None:
    ev = _event(title="Board; budget, hearing \\ " + "é" * 80)
    raw = build_ics(ev, now=NOW)
    assert all(len(line.encode("utf-8")) <= 75 for line in raw.split("\r\n"))
    summary = next(line for line in _lines(raw) if line.startswith("SUMMARY:"))
    assert summary.startswith(
        "SUMMARY:Board"
        + chr(92)
        + "; budget"
        + chr(92)
        + ", hearing "
        + chr(92) * 2
        + " é"
    )


def test_a_zone_the_notice_names_wins_over_the_state() -> None:
    assert time_zone_hint("6:00 PM CST") == "America/Chicago"
    assert time_zone_hint("7 p.m. Eastern") == "America/New_York"
    assert time_zone_hint("5:30 PM PDT") == "America/Los_Angeles"
    assert time_zone_hint("6:00 PM MST", "AZ") == "America/Phoenix"
    assert time_zone_hint("6:00 PM AKST") == "America/Anchorage"
    assert time_zone_hint("6:00 PM") is None
    # Phenix City, AL keeps Eastern time: the notice says so.
    assert meeting_time_zone("6:00 PM ET", "AL") == "America/New_York"
    assert meeting_time_zone("6:00 PM", "AL") == "America/Chicago"
    assert meeting_time_zone("6:00 PM CT", "TX") == "America/Chicago"
    assert meeting_time_zone("6:00 PM", "TX") is None


def test_carriage_returns_cannot_split_a_line() -> None:
    raw = build_ics(
        _event(title="a\rb", source_url="https://example.gov/x\r\nX-EVIL:1"), now=NOW
    )
    assert not any(line.startswith("X-EVIL") for line in _lines(raw))
