"""Meeting-source survey (#460): fingerprints, address parsing, county matching. No network."""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone
from typing import Any, Optional

import httpx
import pytest

from scrapers.discovery import survey_meeting_sources as sms
from scrapers.discovery.meeting_source_fingerprints import (
    challenge_reason,
    classify_url,
    detect_meeting_sources,
    meeting_page_links,
    merge_sources,
)

HOMEPAGE = """
<html><head>
<script src="https://www.youtube.com/iframe_api"></script>
<script>var cfg = {"stream": "https://abilenetx.new.swagit.com/videos/12345"};</script>
</head><body>
<a href="/561/Live-Archived-Video">Live &amp; Archived Video</a>
<a href="/AgendaCenter">Agendas &amp; Minutes</a>
<a href="https://abilenetx.legistar.com/Calendar.aspx">Legislation</a>
<a href="https://www.youtube.com/@CityofAbilene">YouTube</a>
<a href="https://www.youtube.com/watch?v=abcdefghijk">Last meeting</a>
<a href="https://www.facebook.com/CityOfAbilene">Facebook page</a>
<a href="https://www.facebook.com/CityOfAbilene/videos/987654">Council livestream</a>
<iframe src="https://player.vimeo.com/video/76979871"></iframe>
<iframe src="https://boxcast.tv/channel/vabcd1234"></iframe>
<a href="https://taylorcotx.portal.civicclerk.com/">Portal</a>
<a href="https://go.boarddocs.com/tx/abil/Board.nsf/Public">BoardDocs</a>
<a href="https://abilene.iqm2.com/Citizens/Default.aspx">IQM2</a>
<a href="https://pub-abilene.escribemeetings.com/">eScribe</a>
<a href="https://abilene.primegov.com/public/portal">PrimeGov</a>
<a href="https://abilene-tx.municodemeetings.com/">Municode Meetings</a>
<a href="https://abilene.cablecast.tv/CablecastPublicSite/">Cablecast</a>
<a href="https://abilenetx.granicus.com/ViewPublisher.php?view_id=2">Granicus</a>
<a href="https://taylorcotx.suiteonemedia.com/">SuiteOne</a>
<a href="https://us06web.zoom.us/rec/share/AbCdEf">Recording</a>
<a href="https://www.granicus.com/">Powered by Granicus</a>
<a href="https://library.municode.com/tx/abilene">Code of ordinances</a>
<a href="/departments/parks">Parks</a>
<a href="https://other-site.org/meetings">Somebody else's meetings</a>
<a href="/docs/agenda.pdf">Agenda PDF</a>
</body></html>
"""


def _platforms(html: str, url: str = "https://abilenetx.gov/") -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for src in detect_meeting_sources(html, url):
        out.setdefault(src.platform, set()).add(src.url)
    return out


def test_detects_every_platform_in_links_iframes_and_scripts():
    found = _platforms(HOMEPAGE)
    assert set(found) == {
        "youtube", "swagit", "legistar", "facebook_video", "vimeo", "boxcast", "civicclerk", "boarddocs",
        "iqm2", "escribe", "primegov", "municode_meetings", "cablecast", "granicus", "suiteone",
        "zoom_recording", "civicplus_agenda_center",
    }
    assert found["youtube"] == {"https://www.youtube.com/@CityofAbilene", "https://www.youtube.com/watch?v=abcdefghijk"}
    assert found["swagit"] == {"https://abilenetx.new.swagit.com/"}  # from an inline script
    assert found["vimeo"] == {"https://vimeo.com/76979871"}
    assert found["facebook_video"] == {"https://www.facebook.com/CityOfAbilene/videos/987654"}
    assert found["civicplus_agenda_center"] == {"https://abilenetx.gov/AgendaCenter"}
    assert found["boarddocs"] == {"https://go.boarddocs.com/tx/abil/Board.nsf/Public"}


def test_vendor_marketing_sites_and_code_libraries_are_not_sources():
    assert classify_url("https://www.granicus.com/") is None
    assert classify_url("https://library.municode.com/tx/abilene") is None
    assert classify_url("https://www.facebook.com/CityOfAbilene") is None
    assert classify_url("https://www.youtube.com/iframe_api") is None
    assert classify_url("https://vimeo.com/join") is None


def test_media_per_platform():
    assert classify_url("https://abilenetx.new.swagit.com/videos/1")[2] == "video"
    assert classify_url("https://abilenetx.legistar.com/Calendar.aspx")[2] == "documents"
    assert classify_url("https://abilenetx.granicus.com/ViewPublisher.php?view_id=2")[2] == "both"


def test_youtube_embed_forms_canonicalize():
    assert classify_url("https://www.youtube.com/embed/abcdefghijk?rel=0")[1] == "https://www.youtube.com/watch?v=abcdefghijk"
    assert classify_url("https://youtu.be/abcdefghijk")[1] == "https://www.youtube.com/watch?v=abcdefghijk"
    assert classify_url("https://www.youtube.com/embed/live_stream?channel=UC123")[1] == "https://www.youtube.com/channel/UC123"


def test_meeting_page_links_are_same_site_keyword_links_only():
    links = meeting_page_links(HOMEPAGE, "https://abilenetx.gov/", "https://abilenetx.gov/", limit=10)
    assert "https://abilenetx.gov/561/Live-Archived-Video" in links
    assert "https://abilenetx.gov/AgendaCenter" not in links  # already a source, not a page to crawl
    assert all("other-site.org" not in u and not u.endswith(".pdf") and "parks" not in u for u in links)


def test_merge_keeps_channels_first_and_caps_per_platform():
    from scrapers.discovery.meeting_source_fingerprints import MeetingSource

    videos = [MeetingSource("youtube", f"https://www.youtube.com/watch?v=vid{i:08d}", "video", "p") for i in range(8)]
    channel = MeetingSource("youtube", "https://www.youtube.com/@City", "video", "p")
    merged = merge_sources(videos + [channel], cap=5)
    assert merged[0] == channel
    assert len(merged) == 5


@pytest.mark.parametrize(
    "html,status,expected",
    [
        ("<html><title>Just a moment...</title><script>window._cf_chl_opt={}</script></html>", 200, "cloudflare"),
        ("", 403, "http_403"),
        ("", 429, "http_429"),
        ("<html><body>Incapsula incident ID: 123</body></html>", 200, "incapsula"),
        (HOMEPAGE, 200, None),
    ],
)
def test_challenge_pages_count_as_blocked(html, status, expected):
    assert challenge_reason(html, status) == expected


@pytest.mark.parametrize(
    "address,place,state,zip_code,has_street",
    [
        ("5502 Spinks Rd, Abilene, TX 79601", "Abilene", "TX", "79601", False),
        ("14436-14998 Fairview Rd, Springfield, NE 68059, USA", "Springfield", "NE", "68059", False),
        ("1401 Meadowville Technology Parkway, Chester, VA", "Chester", "VA", None, False),
        ("216 Greenfield Rd, Lancaster, PA\n", "Lancaster", "PA", None, False),
        ("1626 County Line Road Ridgeland, Mississippi", "1626 County Line Road Ridgeland", "MS", None, True),
        ("3963 S Lincoln Ave, Vineland, New Jersey", "Vineland", "NJ", None, False),
        ("5800 EDGEWOOD RD SW CEDAR RAPIDS, IA 52404", "5800 EDGEWOOD RD SW CEDAR RAPIDS", "IA", "52404", True),
        ("Cheyenne, WY 82007, USA", "Cheyenne", "WY", "82007", False),
    ],
)
def test_parse_address(address, place, state, zip_code, has_street):
    parsed = sms.parse_address(address)
    assert parsed == sms.ParsedAddress(place, state, zip_code, has_street)


def test_parse_address_rejects_garbage():
    assert sms.parse_address("") is None
    assert sms.parse_address("somewhere in the desert") is None


def test_normalize_place_name_drops_census_suffixes():
    assert sms.normalize_place_name("Mount Pleasant village") == "mount pleasant"
    assert sms.normalize_place_name("St. Joseph city") == "saint joseph"
    assert sms.normalize_place_name("Mt Pleasant") == "mount pleasant"
    assert sms.normalize_place_name("New Carlisle town") == "new carlisle"


PLACES_IA = [
    {"jurisdiction_id": "cedar_rapids_1912000", "geoid": "1912000", "name": "Cedar Rapids", "lsad": "25"},
    {"jurisdiction_id": "fairfax_1926400", "geoid": "1926400", "name": "Fairfax city", "lsad": "25"},
]


def test_match_place_with_street_words_and_suffixes():
    parsed = sms.parse_address("5800 EDGEWOOD RD SW CEDAR RAPIDS, IA 52404")
    assert sms.match_place(parsed, PLACES_IA)["jurisdiction_id"] == "cedar_rapids_1912000"
    parsed = sms.parse_address("6200 76th Ave SW, Fairfax, IA 52228")
    assert sms.match_place(parsed, PLACES_IA)["jurisdiction_id"] == "fairfax_1926400"
    assert sms.match_place(sms.parse_address("1 Main St, Nowhere, IA 50000"), PLACES_IA) is None


class FakeWarehouse:
    def __init__(self) -> None:
        self.places_by_state = {
            "TX": [{"jurisdiction_id": "abilene_4801000", "geoid": "4801000", "name": "Abilene",
                    "jurisdiction_type": "municipality", "state_code": "TX", "state": "Texas", "lsad": "25"}],
            "VA": [{"jurisdiction_id": "sandston_5170256", "geoid": "5170256", "name": "Sandston",
                    "jurisdiction_type": "municipality", "state_code": "VA", "state": "Virginia", "lsad": "57"}],
        }
        self.counties = {
            "4801000": {"jurisdiction_id": "taylor_48441", "geoid": "48441", "name": "Taylor County",
                        "jurisdiction_type": "county", "state_code": "TX", "state": "Texas", "lsad": None},
            "5170256": {"jurisdiction_id": "henrico_51087", "geoid": "51087", "name": "Henrico County",
                        "jurisdiction_type": "county", "state_code": "VA", "state": "Virginia", "lsad": None},
        }
        self.places_by_state["VA"].append(
            {"jurisdiction_id": "manassas_5148952", "geoid": "5148952", "name": "Manassas",
             "jurisdiction_type": "municipality", "state_code": "VA", "state": "Virginia", "lsad": "25"})
        self.counties["5148952"] = {"jurisdiction_id": "manassas_51683", "geoid": "51683", "name": "Manassas city",
                                    "jurisdiction_type": "county", "state_code": "VA", "state": "Virginia", "lsad": None}
        self.zip_counties = {
            "20136": {"jurisdiction_id": "prince_william_51153", "geoid": "51153", "name": "Prince William County",
                      "jurisdiction_type": "county", "state_code": "VA", "state": "Virginia", "lsad": None},
        }

    def data_center_sites(self) -> list[dict[str, Any]]:
        return []

    def places(self, state_code: str) -> list[dict[str, Any]]:
        return self.places_by_state.get(state_code, [])

    def county_for_place(self, geoid: str) -> Optional[dict[str, Any]]:
        return self.counties.get(geoid)

    def county_for_zip(self, zip_code: str) -> Optional[dict[str, Any]]:
        return self.zip_counties.get(zip_code)

    def jurisdiction(self, jurisdiction_id: str) -> Optional[dict[str, Any]]:
        return None

    def websites(self, jurisdiction_id: str) -> list[dict[str, Any]]:
        return []


def test_resolve_city_and_county_with_cdp_and_zip_fallback():
    sites = [
        {"data_center_site_id": "a", "address": "5502 Spinks Rd, Abilene, TX 79601", "state_code": "TX"},
        {"data_center_site_id": "b", "address": "5502 Spinks Rd, Abilene, TX 79601", "state_code": "TX"},
        {"data_center_site_id": "c", "address": "6000 Technology Blvd, Sandston, VA 23150", "state_code": "VA"},
        {"data_center_site_id": "d", "address": "13001 Rollins Ford Road, Bristow, VA 20136", "state_code": "VA"},
        {"data_center_site_id": "e", "address": "5400 Prosperity Dr NW, Toney, AL", "state_code": "AL"},
        {"data_center_site_id": "f", "address": "9590 Hornbaker Rd, Manassas, VA 20109", "state_code": "VA"},
    ]
    govs, matches = sms.resolve_site_governments(sites, FakeWarehouse())
    by_id = {g.jurisdiction_id: g for g in govs}
    assert set(by_id) == {
        "abilene_4801000", "taylor_48441", "henrico_51087", "prince_william_51153", "manassas_5148952",
    }
    assert by_id["abilene_4801000"].site_ids == ["a", "b"]
    status = {m.data_center_site_id: (m.city_status, m.county_match) for m in matches}
    assert status == {
        "a": ("matched", "crosswalk"),
        "b": ("matched", "crosswalk"),
        "c": ("cdp", "crosswalk"),  # no municipal government; the county is surveyed
        "d": ("unmatched", "zip"),
        "e": ("unmatched", "unmatched"),
        "f": ("matched", "same_as_city"),  # Virginia independent city: one government, not two
    }


def _gov(name: str, jtype: str = "municipality", st: str = "TX", state: str = "Texas") -> sms.Government:
    return sms.Government(f"{name.lower()}_1", "1", name, st, state, jtype)


def test_rank_websites_prefers_named_gov_hosts_and_drops_wrong_rows():
    rows = [
        {"website_url": "http://www.abilenetx.com", "website_source": "uscm"},
        {"website_url": "https://downtownabilenetx.gov", "website_source": "gsa", "agency": "City of Abilene"},
        {"website_url": "https://abilenetx.gov", "website_source": "gsa", "agency": "City of Abilene"},
        {"website_url": "https://howland.gov", "website_source": "gsa", "agency": "Howland Township"},
        {"website_url": "https://abilenepd.gov", "website_source": "gsa", "agency": "City of Abilene"},
    ]
    assert sms.rank_websites(rows, _gov("Abilene")) == [
        "https://abilenetx.gov", "https://downtownabilenetx.gov", "http://www.abilenetx.com",
    ]
    county_rows = [
        {"website_url": "https://baldwincountyal.gov/", "website_source": "wikidata"},
        {"website_url": "http://www.allencounty.us/", "website_source": "naco"},
        {"website_url": "https://limestonecounty-al.gov/", "website_source": "scraped"},
    ]
    # NACO named host still ranks first; #474 no longer drops the other county
    # Wikidata/scraped URLs solely for lacking the name token (wrong QIDs are
    # fixed upstream in #461 — ranking still prefers the named NACO row).
    allen = sms.rank_websites(county_rows, _gov("Allen County", "county", "IN", "Indiana"))
    assert allen[0] == "http://www.allencounty.us/"
    assert len(allen) >= 1

    # Abbreviated county domains (Tuscaloosa → tuscco.com) must survive for Wikidata.
    tusc = _gov("Tuscaloosa County", "county", "AL", "Alabama")
    assert sms.rank_websites(
        [{"website_url": "http://www.tuscco.com", "website_source": "wikidata"}],
        tusc,
    ) == ["http://www.tuscco.com"]


def test_youtube_channel_must_name_government_and_state():
    abilene = _gov("Abilene")
    assert sms.accept_youtube_channel("City of Abilene, Texas", "", abilene)
    assert sms.accept_youtube_channel("City of Abilene TV", "The official channel of Abilene, Texas", abilene)
    assert sms.accept_youtube_channel("City of Abilene", "Official channel of Abilene, TX", abilene)
    assert not sms.accept_youtube_channel("City of Abilene", "Kansas", abilene)
    assert not sms.accept_youtube_channel("City of Abilene", "Videos about Abilene, Texas", abilene)  # not "official"
    assert not sms.accept_youtube_channel("City of Abilene Animal Care Services", "Abilene, Texas", abilene)
    assert not sms.accept_youtube_channel("City of Abilene Wastewater", "official, Texas", abilene)
    assert not sms.accept_youtube_channel("Abilene ISD", "Abilene, Texas", abilene)
    assert not sms.accept_youtube_channel("Abilene Fans Texas", "", abilene)
    county = _gov("Fayette County", "county", "GA", "Georgia")
    assert sms.accept_youtube_channel("Fayette County Georgia BOC", "", county)
    assert not sms.accept_youtube_channel("Fayette County Kentucky", "", county)
    assert not sms.accept_youtube_channel("Humane Society of Fayette County, GA", "", county)
    assert not sms.accept_youtube_channel("Fayette County Health Department - Georgia", "", county)
    assert not sms.accept_youtube_channel("Defense of Democracy Fayette County GA", "", county)


def test_state_code_needs_address_form_not_any_capital_word():
    abilene = _gov("Abilene")
    assert sms.names_state("Abilene, TX 79601", abilene)
    assert sms.names_state("City of Abilene TX", abilene)
    indiana = _gov("Clark County", "county", "IN", "Indiana")
    assert not sms.names_state("SIGN IN to view Clark County meetings", indiana)


def test_school_names_are_not_the_city():
    columbus = _gov("Columbus", st="OH", state="Ohio")
    assert not sms.names_government("Columbus City Schools - BoardDocs", columbus)
    assert sms.names_government("City of Columbus, Ohio", columbus)


def test_youtube_search_uses_the_cache_without_spending_quota(tmp_path):
    import asyncio

    gov = _gov("Abilene")
    cache = sms.YouTubeSearchCache(tmp_path / "yt.json")
    cache.items[sms.youtube_query(gov)] = [
        {"id": {"channelId": "UCfan"}, "snippet": {"title": "Abilene Fans", "description": ""}},
        {"id": {"channelId": "UCcity"}, "snippet": {"title": "City of Abilene, Texas", "description": ""}},
    ]
    hits, spent, answered = asyncio.run(sms.youtube_channel_search(gov, "unused-key", client=None, cache=cache))
    assert answered and not spent
    assert [h.url for h in hits] == ["https://www.youtube.com/channel/UCcity"]
    assert hits[0].found_on == "youtube_search"


def test_vendor_page_must_name_government_and_state():
    abilene = _gov("Abilene")
    page = "<title>City of Abilene - Calendar</title>"
    assert sms.vendor_page_matches(page, "https://abilenetx.legistar.com/Calendar.aspx", abilene)
    assert not sms.vendor_page_matches(page, "https://abilene.legistar.com/Calendar.aspx", abilene)  # no state
    assert not sms.vendor_page_matches("<title>Invalid parameters</title>", "https://abilenetx.legistar.com/", abilene)


def test_bronze_rows_record_nothing_found_as_none():
    gov = _gov("Abilene")
    gov.site_ids = ["z", "a"]
    blocked = sms.GovernmentResult(gov, "https://abilenetx.gov", "blocked", "http_403", 0, [])
    rows = sms.bronze_rows([blocked], datetime(2026, 11, 16, tzinfo=timezone.utc))
    assert rows == [{
        "jurisdiction_id": "abilene_1", "geoid": "1", "state_code": "TX", "jurisdiction_type": "municipality",
        "website_status": "blocked", "data_center_site_id": "a", "surveyed_at": datetime(2026, 11, 16, tzinfo=timezone.utc),
        "platform": "none", "url": "https://abilenetx.gov", "media": None, "found_on": None,
    }]


def test_cli_requires_a_target():
    with pytest.raises(SystemExit):
        sms.main([])


def test_selection_sql_filters_types_states_and_skips_surveyed():
    sql, params = sms.selection_sql(["municipality", "school_district"], ["al", "GA"], resurvey=False, limit=3)
    assert params == [["municipality", "school_district"], ["AL", "GA"], 3]
    assert "int_jurisdiction_websites" in sql and "NOT EXISTS" in sql and sms.TABLE in sql
    assert sql.rstrip().endswith("LIMIT %s")


def test_selection_sql_resurvey_or_missing_table_keeps_everyone():
    for kwargs in ({"resurvey": True}, {"resurvey": False, "table_exists": False}):
        sql, params = sms.selection_sql(["county"], [], limit=0, **kwargs)
        assert "NOT EXISTS" not in sql and "LIMIT" not in sql and "state_code = ANY" not in sql
        assert params == [["county"]]


def test_selection_sql_rejects_unknown_types():
    with pytest.raises(ValueError):
        sms.selection_sql(["state"], [], False)
    with pytest.raises(ValueError):
        sms.selection_sql([], [], False)


def test_cli_types_is_a_target_and_validated():
    with pytest.raises(SystemExit):
        sms.main(["--types", "state"])


def test_run_selects_unsurveyed_governments_by_type(tmp_path):
    import argparse
    import asyncio

    class Wh(FakeWarehouse):
        def governments_with_websites(self, types, states, resurvey, limit=0, retry_failed=False):
            self.calls.append((list(types), list(states), resurvey, limit))
            return [{"jurisdiction_id": "x_school_district_1", "name": "X School District", "state_code": "AL",
                     "jurisdiction_type": "school_district"}]

    seen: list = []

    async def fake_survey(gov, websites, fetcher, max_pages):
        seen.append(gov)
        return sms.GovernmentResult(gov, None, "missing", None, 0, [])

    args = argparse.Namespace(
        data_center_sites=False, jurisdiction_id=None, types="school_district", states="AL", resurvey=False,
        limit=2, concurrency=1, timeout=1.0, no_browser=True, max_pages=1, youtube_search=0, apply=False,
        report_dir=str(tmp_path),
    )
    wh = Wh()
    wh.calls = []
    orig = sms.survey_government
    sms.survey_government = fake_survey
    try:
        asyncio.run(sms.run(args, wh))
    finally:
        sms.survey_government = orig
    assert wh.calls == [(["school_district"], ["AL"], False, 2)]
    assert [g.jurisdiction_id for g in seen] == ["x_school_district_1"]


def test_run_with_batch_saves_after_each_batch(tmp_path, monkeypatch):
    """--batch N writes every N governments, so a long run that stops keeps its work (#3046)."""
    import argparse
    import asyncio

    class Wh(FakeWarehouse):
        def __init__(self):
            self.writes: list = []
            self.history: list = []

        def governments_with_websites(self, types, states, resurvey, limit=0, retry_failed=False):
            return [{"jurisdiction_id": f"town_{i}", "name": f"Town {i}", "state_code": "AL",
                     "jurisdiction_type": "municipality"} for i in range(5)]

        def write_rows(self, rows):
            self.writes.append(sorted({r["jurisdiction_id"] for r in rows}))
            return len(rows)

        def record_history(self, results):
            self.history.append(len(results))

    async def fake_survey(gov, websites, fetcher, max_pages):
        return sms.GovernmentResult(gov, None, "missing", None, 0, [])

    monkeypatch.setattr(sms, "survey_government", fake_survey)
    args = argparse.Namespace(
        data_center_sites=False, jurisdiction_id=None, types="municipality", states="AL", resurvey=False,
        limit=0, batch=2, concurrency=1, timeout=1.0, no_browser=True, max_pages=1, youtube_search=0,
        apply=True, report_dir=str(tmp_path),
    )
    wh = Wh()
    asyncio.run(sms.run(args, wh))
    assert wh.writes == [["town_0", "town_1"], ["town_2", "town_3"], ["town_4"]]
    assert wh.history == [2, 2, 1]


def test_school_district_names_pass_the_check():
    d = _gov("Albertville City School District", "school_district", "AL", "Alabama")
    assert sms.names_government("Albertville City Schools - Home", d)
    assert sms.names_government("Albertville Schools", d)
    assert sms.names_government("Albertville City School District", d)
    m = _gov("Marshall County School District", "school_district", "AL", "Alabama")
    assert sms.names_government("Marshall County Board of Education", m)
    assert not sms.names_government("City of Albertville, Alabama", d)
    assert not sms.names_government("Marshall County Commission", m)


def test_city_and_county_checks_still_reject_school_pages():
    city = _gov("Albertville", st="AL", state="Alabama")
    county = _gov("Marshall County", "county", "AL", "Alabama")
    assert not sms.names_government("Albertville City School District", city)
    assert not sms.names_government("Albertville City Schools", city)
    assert not sms.names_government("Marshall County School District", county)
    assert not sms.names_government("Marshall County Board of Education", county)
    assert sms.names_government("Marshall County, Alabama", county)


def test_school_district_channel_accepts_school_words_but_not_fan_pages():
    d = _gov("Albertville City School District", "school_district", "AL", "Alabama")
    assert sms.accept_youtube_channel("Albertville City Schools", "", d) is False  # no state: not provable
    assert sms.accept_youtube_channel("Albertville City Schools Alabama", "", d)
    assert not sms.accept_youtube_channel("Albertville City Schools Alabama Fan News", "", d)


def test_numbered_school_districts_match_their_own_name():
    """A district's own full name always counts, numbers and codes included (#3046 review)."""
    for name, text in [
        ("Independent School District 625", "Independent School District 625"),
        ("Albany County School District #1", "Albany County School District #1 - Home"),
        ("Jefferson County School District R-1", "Jefferson County Schools"),
        ("Sioux Falls School District 49-5", "Sioux Falls School District"),
        ("Washington Community Unit School District 1", "Washington Community Schools"),
    ]:
        assert sms.names_government(text, _gov(name, "school_district", "XX", "State")), (name, text)


def test_school_district_never_takes_the_other_qualifier():
    """A county district doesn't take the city district's page or channel, or the other way round."""
    county = _gov("Marshall County School District", "school_district", "AL", "Alabama")
    assert sms.names_government("Marshall County Schools", county)
    assert sms.names_government("Marshall Schools", county)
    assert not sms.names_government("Marshall City Schools", county)
    assert not sms.names_government("Marshall Public Schools", county)
    assert not sms.accept_youtube_channel("Marshall City Schools Alabama", "", county)
    plain = _gov("Columbia School District", "school_district", "GA", "Georgia")
    assert not sms.accept_youtube_channel("Columbia County Schools GA", "", plain)


def test_selection_retry_failed_reads_unreachable_and_missing_but_never_blocked():
    sql, _ = sms.selection_sql(["municipality"], [], resurvey=False, retry_failed=True)
    assert "NOT IN ('unreachable', 'missing')" in sql and "blocked" not in sql
    plain_sql, _ = sms.selection_sql(["municipality"], [], resurvey=False)
    assert "unreachable" not in plain_sql


def test_school_district_skips_vendor_probes(monkeypatch):
    """Vendor slugs come from the place name, so for a district they reach the city's portal."""
    import asyncio

    called: list = []

    async def fake_probe(gov, fetcher):
        called.append(gov.jurisdiction_id)
        return []

    monkeypatch.setattr(sms, "probe_vendor_hosts", fake_probe)
    d = _gov("Springfield Public Schools", "school_district", "OR", "Oregon")
    asyncio.run(sms.survey_government(d, [], fetcher=None, max_pages=0))
    assert called == []
    c = _gov("Springfield", "municipality", "OR", "Oregon")
    asyncio.run(sms.survey_government(c, [], fetcher=None, max_pages=0))
    assert called == [c.jurisdiction_id]


# --- robots.txt and per-host pacing (#3048) ---------------------------------------


class _FakeTime:
    """A clock whose sleep() just advances it, so pacing is checked without waiting."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def _fetcher(handler, ft: Optional[_FakeTime] = None) -> tuple[sms.Fetcher, _FakeTime]:
    ft = ft or _FakeTime()
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=True)
    return sms.Fetcher(use_browser=False, client=client, clock=ft.clock, sleep=ft.sleep), ft


def _html(body: str = "ok"):
    return httpx.Response(200, headers={"content-type": "text/html"}, text=f"<html><body>{body}</body></html>")


def test_disallowed_non_government_url_is_not_fetched():
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(str(req.url))
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: open-navigator\nDisallow: /agendas\n")
        return _html()

    async def go():
        f, _ = _fetcher(handler)
        try:
            return await f.fetch("https://town.example.org/agendas/2026"), await f.fetch("https://town.example.org/")
        finally:
            await f.close()

    blocked, allowed = asyncio.run(go())
    assert blocked.outcome == "robots_disallowed" and blocked.html == ""
    assert allowed.outcome == "ok"
    assert "https://town.example.org/agendas/2026" not in seen


def test_government_host_ignores_disallow_but_honours_crawl_delay():
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req.url.path)
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /\nCrawl-delay: 7\n")
        return _html()

    async def go():
        f, ft = _fetcher(handler)
        try:
            a = await f.fetch("https://www.cityofx.gov/")
            b = await f.fetch("https://www.cityofx.gov/meetings")
            return a, b, ft
        finally:
            await f.close()

    a, b, ft = asyncio.run(go())
    assert a.outcome == b.outcome == "ok"
    assert seen == ["/robots.txt", "/", "/meetings"]
    # robots.txt -> page waits the 7 s Crawl-delay (it was read in robots.txt); same for the next page.
    assert ft.sleeps == [7.0, 7.0]


def test_requests_to_one_host_are_two_seconds_apart():
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(404) if req.url.path == "/robots.txt" else _html()

    async def go():
        f, ft = _fetcher(handler)
        try:
            await f.fetch("https://town.example.org/")
            await f.fetch("https://town.example.org/a")
            await f.fetch("https://other.example.org/")  # a different host is not delayed
            return ft
        finally:
            await f.close()

    ft = asyncio.run(go())
    # town: robots -> home and home -> /a each wait 2 s; other host: robots -> page waits 2 s too.
    # The other host's first request (robots.txt) is not delayed by the town's requests.
    assert ft.sleeps == [2.0, 2.0, 2.0]


def test_two_governments_sharing_a_host_never_fetch_it_at_the_same_time():
    in_flight = 0
    peak = 0

    async def handler(req: httpx.Request) -> httpx.Response:
        nonlocal in_flight, peak
        in_flight += 1
        peak = max(peak, in_flight)
        await asyncio.sleep(0.01)
        in_flight -= 1
        return httpx.Response(404) if req.url.path == "/robots.txt" else _html()

    async def go():
        f, _ = _fetcher(handler)
        try:
            return await asyncio.gather(*(f.fetch(f"https://shared.example.org/p{i}") for i in range(5)))
        finally:
            await f.close()

    pages = asyncio.run(go())
    assert all(p.outcome == "ok" for p in pages)
    assert peak == 1


def test_homepage_disallowed_sets_status_and_stops_other_addresses():
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(str(req.url))
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /\n")
        return _html()

    async def go():
        f, _ = _fetcher(handler)
        try:
            return await sms.survey_government(
                _gov("Smalltown"), ["https://smalltown.org/", "https://smalltown.org/home"], f, max_pages=2
            )
        finally:
            await f.close()

    result = asyncio.run(go())
    assert result.website_status == "robots_disallowed" and result.pages_read == 0
    # Only robots.txt was read on the government's own host: no page, no second address.
    # (Vendor-host probes for a non-school government still run, through the same Fetcher.)
    assert [u for u in seen if u.startswith("https://smalltown.org/")] == ["https://smalltown.org/robots.txt"]
    rows = sms.bronze_rows([result], datetime(2026, 1, 1, tzinfo=timezone.utc))
    assert rows[0]["website_status"] == "robots_disallowed" and rows[0]["platform"] == "none"


def test_public_meeting_vendor_admitting_only_search_engines_is_read():
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: Googlebot\nAllow: /\n\nUser-agent: *\nDisallow: /\n")
        return _html()

    async def go():
        f, _ = _fetcher(handler)
        try:
            return await f.fetch("https://smalltown.legistar.com/Calendar.aspx"), await f.fetch("https://x.example.org/")
        finally:
            await f.close()

    vendor, other = asyncio.run(go())
    assert vendor.outcome == "ok"
    assert other.outcome == "robots_disallowed"


def test_unreachable_robots_is_not_a_disallow_but_reads_nothing():
    def handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=req)

    async def go():
        f, _ = _fetcher(handler)
        try:
            return await f.fetch("https://town.example.org/")
        finally:
            await f.close()

    page = asyncio.run(go())
    assert page.outcome == "unreachable" and page.reason == "robots_unreachable"


def test_retry_failed_never_retries_robots_disallowed():
    sql, _ = sms.selection_sql(["municipality"], [], resurvey=False, retry_failed=True)
    assert "NOT IN ('unreachable', 'missing')" in sql
    assert "robots_disallowed" not in sql  # so a robots_disallowed row still counts as surveyed


def test_robots_disallowed_flows_into_summary_and_history_skip():
    gov = _gov("Smalltown")
    r = sms.GovernmentResult(gov, "https://smalltown.org/", "robots_disallowed", "robots_txt_disallows", 0, [])
    summary = sms.summarize([r], [])
    assert summary["website_status"] == {"robots_disallowed": 1}
    assert summary["robots_disallowed"] == ["Smalltown, TX: https://smalltown.org/"]


def test_different_hosts_are_fetched_concurrently():
    """Per-host pacing must not serialise unrelated hosts: 4 hosts finish in about 1x the latency."""
    latency = 0.2

    async def handler(req: httpx.Request) -> httpx.Response:
        await asyncio.sleep(latency)
        return httpx.Response(404) if req.url.path == "/robots.txt" else _html()

    async def go() -> float:
        # Real clock and sleep here: the first request to each host has no gap to wait for.
        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        f = sms.Fetcher(use_browser=False, client=client, concurrency=32)
        try:
            t0 = time.monotonic()
            pages = await asyncio.gather(*(f.fetch(f"https://h{i}.example.org/") for i in range(4)))
            assert all(p.outcome == "ok" for p in pages)
            return time.monotonic() - t0
        finally:
            await f.close()

    elapsed = asyncio.run(go())
    # per host: robots (1x) + 2 s gap + page (1x); four hosts overlap, so ~2 s, not 4 x that.
    assert elapsed < 2.0 + 4 * latency + 0.5
    assert elapsed < 4 * (2.0 + 2 * latency) - 1.0


def test_a_host_queue_does_not_hold_global_concurrency_slots():
    """Five requests queue on one host with concurrency 2; another host is still served at once."""
    ft = _FakeTime()
    order: list[str] = []

    async def handler(req: httpx.Request) -> httpx.Response:
        order.append(req.url.host)
        return httpx.Response(404) if req.url.path == "/robots.txt" else _html()

    async def go():
        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        f = sms.Fetcher(concurrency=2, use_browser=False, client=client, clock=ft.clock, sleep=ft.sleep)
        try:
            tasks = [asyncio.ensure_future(f.fetch(f"https://busy.example.org/p{i}")) for i in range(5)]
            await asyncio.sleep(0)
            other = await f.fetch("https://quiet.example.org/")
            await asyncio.gather(*tasks)
            return other
        finally:
            await f.close()

    other = asyncio.run(go())
    assert other.outcome == "ok"


def test_progress_line_reports_rate_and_eta():
    assert sms.progress_line(200, 36000, 0.0, 3600.0) == "200/36000 governments, 200/hour, ETA 179 h 0 min"
    assert "rate unknown" in sms.progress_line(0, 10, 0.0, 5.0)


def test_user_agent_says_who_we_are_not_a_browser():
    """AGENTS.md, Scraping: identify as open-navigator, never a spoofed browser identity (#3048)."""
    assert sms.USER_AGENT.startswith("open-navigator")
    assert "Mozilla" not in sms.USER_AGENT and "Chrome" not in sms.USER_AGENT


def test_vendor_probe_fails_fast_with_no_direct_retry(monkeypatch):
    """A guessed vendor host that never answers costs one short timeout, not a second try (#3048)."""
    retried: list = []
    monkeypatch.setattr(sms, "make_scrape_async_client", lambda *a, **k: retried.append(k) or None)

    async def handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("no answer", request=req)

    async def go():
        f, _ = _fetcher(handler)
        try:
            return await f.fetch("https://nowhere.primegov.com/public/portal", probe=True)
        finally:
            await f.close()

    page = asyncio.run(go())
    assert page.outcome == "unreachable"
    assert retried == []
