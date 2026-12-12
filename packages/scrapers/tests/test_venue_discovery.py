"""Venue discovery (#3380 part 2): name patterns, variant merging, CivicPlus parsing on saved pages."""

from __future__ import annotations

from pathlib import Path

import pytest
from scrapers.venues.citysite import (
    detect_platform,
    homepage_calendar_link,
    looks_like_ics,
    parse_calendar_feeds,
    parse_facilities,
)
from scrapers.venues.names import (
    Mention,
    looks_like_person,
    matches_seed,
    merge_variants,
    normalize,
    venue_kind,
)
from scrapers.venues.registry import load_venues

FIX = Path(__file__).parent / "fixtures" / "venues"


@pytest.mark.parametrize(
    ("name", "kind"),
    [
        ("Mercedes-Benz Amphitheater", "amphitheater"),
        ("Riverwalk Amphitheatre", "amphitheater"),
        ("Bessemer Civic Center", "civic_center"),
        ("Florence Coliseum", "coliseum"),
        ("Legacy Arena", "arena"),
        ("Carver Community Center", "community_center"),
        ("Willow Wood Recreation Center", "community_center"),
        ("Government Plaza", "plaza"),
        ("Snow Hinton Park", "park"),
        ("Railroad Park", "park"),
    ],
)
def test_venue_kind(name, kind):
    assert venue_kind(name) == kind


@pytest.mark.parametrize(
    "name",
    [
        "Amphitheater Road",  # a road
        "Coliseum Boulevard",
        "Park Board",
        "Park and Rec",
        "National Park",
        "RV Park",
        "Industrial Park",
        "Civic Center",  # a type of place, not one place
        "Mayor Smith Plaza",  # a title-led name is a person
        "Planning Commission",
    ],
)
def test_not_a_venue(name):
    assert venue_kind(name) is None or looks_like_person(name)


def test_looks_like_person():
    assert looks_like_person("Councilman Jones Arena")
    assert looks_like_person("John Smith")
    assert not looks_like_person("Snow Hinton Park")


def test_normalize_folds_spelling():
    assert normalize("Riverwalk Amphitheatre") == normalize(
        "river walk amphitheater".replace("river walk", "riverwalk")
    )
    assert normalize("Mercedes-Benz Amphitheater") == "mercedes benz amphitheater"
    assert normalize("Kelly Ingram Park's") == normalize("Kelly Ingram Park")
    assert normalize("The Bessemer Civic Centre") == "bessemer civic center"


def test_merge_variants_joins_shorter_name():
    ms = [
        Mention("Mercedes-Benz Amphitheater", "tuscaloosa_0177256", "v1"),
        Mention("Benz Amphitheater", "tuscaloosa_0177256", "v2"),
        Mention("Tuscaloosa Mercedes-Benz Amphitheater", "tuscaloosa_0177256", "v3"),
        Mention("Mercedes-Benz Amphitheater", "tuscaloosa_0177256", "v2"),
    ]
    (cl,) = merge_variants(ms)
    assert cl.video_ids == {"v1", "v2", "v3"}
    assert len(cl.variants) == 3


def test_merge_does_not_join_ambiguous_or_other_places():
    ms = [
        Mention("Hinton Park", "j1", "v1"),
        Mention("Snow Hinton Park", "j1", "v2"),
        Mention(
            "Old Hinton Park", "j1", "v3"
        ),  # two longer names match: nothing merges
        Mention("Memorial Park", "j1", "v4"),
        Mention("Memorial Park Recreation Center", "j1", "v5"),  # another kind
        Mention("Memorial Park", "j2", "v6"),  # another jurisdiction
    ]
    names = sorted((c.jurisdiction_id, c.canonical_name) for c in merge_variants(ms))
    assert len(names) == 6


def test_merge_drops_non_venues_and_people():
    ms = [
        Mention("Amphitheater Road", "j1", "v1"),
        Mention("Dr. Smith Plaza", "j1", "v2"),
    ]
    assert merge_variants(ms) == []


def test_seed_match_finds_amphitheater():
    (seed,) = [
        v
        for v in load_venues()
        if v.venue_id == "mercedes_benz_amphitheater_tuscaloosa"
    ]
    names = [seed.venue_name, *seed.name_variants]
    assert matches_seed(["Tuscaloosa Mercedes-Benz Amphitheater"], names)
    assert matches_seed(["Benz Amphitheater"], names)
    assert not matches_seed(["Riverwalk Amphitheater"], names)


def test_detect_platform():
    assert detect_platform((FIX / "civicplus_home.html").read_text()) == "civicplus"
    assert detect_platform('<link href="/wp-content/themes/x.css">') == "wordpress"
    assert detect_platform("<html><body>hello</body></html>") == "unknown"


def test_homepage_calendar_link():
    html = '<a href="/library">Library</a><a href="/events-and-calendar/">Events</a><a href="https://other.org/calendar">x</a>'
    assert (
        homepage_calendar_link(html, "https://www.example.gov/")
        == "https://www.example.gov/events-and-calendar/"
    )
    assert (
        homepage_calendar_link("<a href='/about'>About</a>", "https://www.example.gov/")
        is None
    )


def test_parse_facilities_civicplus():
    fac = parse_facilities(
        (FIX / "civicplus_facilities.html").read_text(),
        "https://www.hooveralabama.gov/Facilities",
    )
    assert len(fac) == 4
    first = fac[0]
    assert first.name == "Georgetown Lake Park"
    assert first.address == "2899 Georgetown Drive, Hoover, AL, 35216"
    assert (
        first.page_url
        == "https://www.hooveralabama.gov/Facilities/Facility/Details/Georgetown-Lake-Park-2"
    )


def test_parse_calendar_feeds_civicplus():
    feeds = parse_calendar_feeds(
        (FIX / "civicplus_calendar.html").read_text(),
        "https://www.hooveralabama.gov/calendar.aspx",
    )
    assert feeds.ics_url == "https://www.hooveralabama.gov/iCalendar.aspx"
    assert feeds.rss_url == "https://www.hooveralabama.gov/rss.aspx"
    assert feeds.feed_url == feeds.ics_url


def test_looks_like_ics():
    assert looks_like_ics("BEGIN:VCALENDAR\nVERSION:2.0")
    assert not looks_like_ics("<html>")


def test_modifier_blocks_merge():
    ms = [
        Mention("Birmingham Park", "j1", "v1"),
        Mention("North Birmingham Park", "j1", "v2"),
    ]
    assert len(merge_variants(ms)) == 2


@pytest.mark.parametrize(
    "name",
    [
        "Woodland Park Church",
        "Hillman Park Neighborhood Association",
        "Oak Plaza Apartments",
        "Is Rosa Park",
        "Forest Park South Avondale Neighborhood Association",
    ],
)
def test_fragments_and_organizations_are_not_venues(name):
    assert venue_kind(name) is None


def _city_client(seen: list[str], *, block: str | None = None):
    import httpx

    pages = {
        "/": (FIX / "civicplus_home.html").read_text(),
        "/Facilities": (FIX / "civicplus_facilities.html").read_text(),
        "/calendar.aspx": (FIX / "civicplus_calendar.html").read_text(),
    }

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        seen.append(path)
        if path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        if block and path == block:
            return httpx.Response(
                403, text="forbidden", headers={"content-type": "text/html"}
            )
        if path in pages:
            return httpx.Response(
                200, text=pages[path], headers={"content-type": "text/html"}
            )
        return httpx.Response(404, text="nope", headers={"content-type": "text/html"})

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def _read(tmp_path, seen, **kw):
    import asyncio

    from scrapers.venues.discover import read_city
    from scrapers.venues.fetch import VenueFetcher

    async def run():
        f = VenueFetcher(_city_client(seen, **kw))
        f._polite.min_interval_s = 0.0
        return await read_city(
            f, "AL", "hoover_0135896", "https://www.hooveralabama.gov", tmp_path
        )

    return asyncio.run(run())


def test_read_city_civicplus_bounded_and_cached(tmp_path):
    seen: list[str] = []
    res = _read(tmp_path, seen)
    assert res.site["platform"] == "civicplus"
    assert (
        res.site["calendar_feed_url"] == "https://www.hooveralabama.gov/iCalendar.aspx"
    )
    assert res.site["facility_count"] == 4 and len(res.candidates) == 4
    assert res.site["requests"] <= 6
    assert {c["source"] for c in res.candidates} == {"city_site"}
    first_run = len(seen)
    _read(tmp_path, seen)  # cached: no second request
    assert len(seen) == first_run


def test_read_city_stops_on_403(tmp_path):
    seen: list[str] = []
    res = _read(tmp_path, seen, block="/Facilities")
    assert res.site["status"] == "blocked"
    assert "/calendar.aspx" not in seen
    again: list[str] = []
    _read(tmp_path, again, block="/Facilities")
    assert "/Facilities" not in again  # the block is remembered
