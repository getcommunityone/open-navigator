"""CivicPlus government calendars (#5780): what one month's list gives, which entries are meetings, what is saved. No network."""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, time
from types import SimpleNamespace

import pytest
from scrapers.platforms.http import Blocked
from scrapers.venues import civicplus_calendar as cal

CITY = cal.Site("sampleton_0100000", "city", "https://www.sampleton.org")
TODAY = date(2026, 12, 30)


def entry(eid, title, printed, start, place="", street="", description=""):
    """One list entry in the markup these sites use, stray tags included."""
    where = f'<div class="eventLocation fr-element fr-view">@ <div class="name"><p>{place}</p></div></div>' if place else ""
    road = f'<span itemprop="streetAddress">{street}</span>' if street else ""
    return f"""<li><h3> <a id="eventTitle_{eid}" href="/Calendar.aspx?EID={eid}&month=1&year=2027&day=30&calType=0"><span>{title}</span></a></h3></a></h3>
<div class="subHeader"><div class="date">{printed}</div>{where}</div>
<div class="hidden" itemscope itemtype="http://schema.org/Event"><span itemprop="name">{title}</span>
<span itemprop="startDate" class="hidden">{start}</span><p itemprop="description"><p>{description}</p></p>
<span itemprop="location" itemscope itemtype="http://schema.org/Place"><span itemprop="name"><p>{place}</p></span>
<span class="hidden" itemprop="address" itemscope>{road}<span itemprop="addressLocality">Sampleton</span>
<span itemprop="addressRegion">AL</span><span itemprop="postalCode">35000</span></span></span></div></li>"""


def month(*entries):
    return f'<div class="calendars"><div id="CID14" class="calendar"><ol>{"".join(entries)}</ol></div></div>'


COUNCIL = entry(1, "City Council", "January&nbsp;11,&nbsp;2027,&nbsp;7:00 PM", "2027-01-11T19:00:00", "City Hall (Council Chamber)", "56 Church Street")


def only(html, site=CITY):
    [e] = cal.parse_month(html, site, TODAY)
    return e


def test_a_meeting_gives_its_time_room_address_and_page():
    e = only(month(COUNCIL))
    assert (e.title, e.event_date, e.start_time) == ("City Council", date(2027, 1, 11), time(19, 0))
    assert e.location_text == "City Hall (Council Chamber)"
    assert e.address_text == "56 Church Street, Sampleton, AL 35000"
    assert e.source_url == "https://www.sampleton.org/Calendar.aspx?EID=1&month=1&year=2027&day=11&calType=0"
    assert (e.kept, e.drop_reason) == (False, cal.MEETING)


def test_nothing_is_filled_in_that_the_entry_does_not_print():
    e = only(month(entry(2, "Holiday Parade", "December 6, 2026, All Day", "2026-12-06T00:00:00")))
    # midnight is the page's stand-in for "All Day", and every entry carries the city and ZIP whether or not it has a street
    assert (e.start_time, e.location_text, e.address_text, e.event_end_date) == (None, None, None, None)


def test_an_event_over_several_days_keeps_its_last_day():
    e = only(month(entry(3, "Art Fair", "June 4, 2027, 9:00 AM - June 6, 2027, 5:00 PM", "2027-06-04T09:00:00")))
    assert (e.event_date, e.event_end_date) == (date(2027, 6, 4), date(2027, 6, 6))


@pytest.mark.parametrize("title, reason", [
    ("Planning Commission", cal.MEETING), ("Board of Zoning Adjustment", cal.MEETING), ("City Council Work Session", cal.MEETING),
    ("Library Board", cal.MEETING), ("BOE: Board of Equalization", cal.MEETING), ("BOCC: Business Meeting", cal.MEETING),
    ("Rental Review Board Meeting", cal.MEETING), ("Council Chamber Reserved", "reservation_or_rental"),
    ("Commissioner's Court", cal.MEETING), ("AFL - CIO Labor Council Meeting", cal.OTHER_BODY), ("Military Retiree Council Meeting", cal.OTHER_BODY),
    ("City Council Meeting - CANCELED", "closure_or_cancellation"),
    ("Board of Education", cal.OTHER_BODY), ("Chamber of Commerce Board", cal.OTHER_BODY), ("Library Foundation Board", cal.OTHER_BODY),
    ("Farmers Market", None), ("City Hall Closed - New Year's Day", "closure_or_cancellation"),
    ("Coffee with the Council", "unclassified"), ("Board Game Night", "unclassified"), ("Planning Board Application Deadline", "unclassified"),
    ("Community Church Christmas Concert", "religious_service"), ("Candidate Forum", "political_event"),
    ("Better Ballots Workshop: Ranked Choice Voting", "political_event"), ("378th District Court Docket - Court Holiday", "unclassified"),
    ("Christmas Day", "unclassified"), ("Patrol Rifle Class", "unclassified"), ("Christmas Parade", None), ("Martin Luther King Jr. Parade and Festivities", None),
    ("Martin Luther King, Jr. Day", "unclassified"), ("Holiday Concert", None),
])
def test_what_each_entry_is(title, reason):
    e = only(month(entry(4, title, "January 5, 2027, 5:30 PM", "2027-01-05T17:30:00")))
    assert (e.drop_reason, e.kept) == (reason, reason is None)


def test_a_school_districts_own_board_is_its_meeting():
    district = cal.Site("sampleton_schools_0100001", "school_district", "https://www.sampletonschools.org")
    assert only(month(entry(5, "Board of Education", "January 5, 2027, 5:30 PM", "2027-01-05T17:30:00")), district).drop_reason == cal.MEETING


def test_an_entry_with_no_readable_date_is_skipped():
    assert cal.parse_month(month(entry(6, "City Council", "soon", "")), CITY, TODAY) == []


def test_the_months_asked_cross_the_new_year():
    assert cal.months_from(date(2026, 12, 30)) == [(2026, 12), (2027, 1), (2027, 2)]


class Client:
    def __init__(self, *answers):
        self.answers, self.asked = list(answers), []

    async def get(self, url, **_):
        self.asked.append(url)
        a = self.answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return SimpleNamespace(text=a)


def test_one_request_a_month_and_an_entry_seen_twice_counts_once():
    client = Client(month(COUNCIL), month(COUNCIL), month())
    result = asyncio.run(cal.read_site(CITY, client, TODAY))
    assert client.asked == [f"https://www.sampleton.org/calendar.aspx?view=list&year={y}&month={m}" for y, m in [(2026, 12), (2027, 1), (2027, 2)]]
    assert (result.outcome, len(result.entries)) == ("read", 1)


def test_a_refusal_ends_the_visit_and_saves_nothing():
    client = Client(month(COUNCIL), Blocked("403"))
    result = asyncio.run(cal.read_site(CITY, client, TODAY))
    assert len(client.asked) == 2
    assert result.entries == [] and result.outcome not in ("read", "empty")


class Vendor:
    """Every site is asked through one client; the ones in ``refusing`` answer 429."""

    def __init__(self, refusing):
        self.refusing, self.asked = refusing, set()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    async def get(self, url, **_):
        host = url.split("/")[2]
        self.asked.add(host)
        if self.refusing(int(host.split(".")[0])):
            raise Blocked(f"{url}: http_429")
        return SimpleNamespace(text=month())


def _run(refusing, count=120):
    sites = [cal.Site(f"t{i}", "city", f"https://{i}.example.org") for i in range(count)]
    vendor = Vendor(refusing)
    outcomes = asyncio.run(cal.run(sites, concurrency=1, on_result=lambda r: None, today=TODAY, client=vendor))
    return vendor, outcomes


def test_the_run_stops_when_many_sites_say_too_many_requests():
    vendor, outcomes = _run(lambda i: i >= 20)
    assert outcomes["blocked"] == cal.BRAKE_AFTER and outcomes["not_asked"] == 90
    assert len(vendor.asked) == 30


def test_a_few_refusals_far_apart_do_not_stop_the_run():
    vendor, outcomes = _run(lambda i: i % 10 == 0)
    assert outcomes["not_asked"] == 0 and len(vendor.asked) == 120


def test_reading_an_unchanged_entry_again_renews_its_row():
    at = datetime(2026, 12, 30, tzinfo=UTC)
    first, again, moved = (
        cal.rows_for(cal.SiteResult(CITY, cal.parse_month(page, CITY, TODAY)), at)[0]
        for page in (month(COUNCIL), "<!-- a new token -->" + month(COUNCIL), month(COUNCIL.replace("Council Chamber", "Room 2")))
    )
    key = ("city_calendar_id", "source_event_key", "raw_html_sha256")
    assert [first[k] for k in key] == [again[k] for k in key]
    assert first["raw_html_sha256"] != moved["raw_html_sha256"]
    assert first["city_calendar_id"] == "civicplus:sampleton_0100000"


def test_every_value_the_save_names_is_given():
    row = cal.rows_for(cal.SiteResult(CITY, cal.parse_month(month(COUNCIL), CITY, TODAY)), datetime(2026, 12, 30, tzinfo=UTC))[0]
    assert "address_text = EXCLUDED.address_text" in cal.SAVE_SQL
    assert cal.SAVE_SQL % {k: "x" for k in row}  # a name the row lacks raises KeyError


def test_the_sites_address_is_the_portals_host():
    assert cal.base_url("https://www.sampleton.org/AgendaCenter/City-Council-2") == "https://www.sampleton.org"
