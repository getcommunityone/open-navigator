"""Guard: a channel whose title or @handle names another government is not assigned
on name evidence alone (#514, #515). Pure: no network, no database."""

from __future__ import annotations

import asyncio

import pytest

from scrapers.discovery.channel_government_mismatch import (
    DescriptionPlaceClaim,
    JurisdictionRef,
    build_jurisdiction_index,
    channel_videos_name_other_government,
    evaluate_channel_says,
    extract_description_place_claims,
    handle_text,
    match_host_to_jurisdictions,
    named_governments,
    real_channel_title,
    title_names_other_government,
)

# Verbatim titles from bronze.bronze_event_youtube (channel UCXouBUErOAg75vra7x9iBGQ,
# filed under Gordon GA / Douglas GA before #514).
BROOKS_BOC = "BROOKS COUNTY BOARD OF COMMISSIONERS REGULAR MONTHLY MEETING FEB 2, 2026 IN Quitman, Georgia"
QUITMAN = "QUITMAN CITY COUNCIL MEETING FEB 3, 2026 WITH THE PUBLIC RIGHT TO KNOW    TUESDAY"
QUITMAN_GA = "Quitman, GA. City Council Meeting March 3, 2026 With George Boston Rhynes/The Getto Free Press News."
VALDOSTA = "Valdosta City Council Meeting WORK Session June 4, 2024 With The Getto Free Press.  G.B.R."


def _other(title: str, name: str, jtype: str, state: str = "GA", url: str = "") -> str | None:
    return title_names_other_government(
        title, jurisdiction_name=name, jurisdiction_type=jtype, state_code=state, channel_url=url
    )


# ── #515: City of Bartow FL vs Bartow County GA ─────────────────────────────


def test_city_of_bartow_handle_is_not_bartow_county() -> None:
    url = "https://www.youtube.com/@CityOfBartow"
    assert handle_text(url) == "City Of Bartow"
    # Even with no real title, the handle gives the channel away.
    assert _other("", "Bartow County", "county", url=url) == "names_city_not_county"
    assert _other("City of Bartow", "Bartow County", "county") == "names_city_not_county"


def test_city_of_bartow_fits_the_florida_city() -> None:
    assert _other("City of Bartow", "Bartow", "municipality", "FL") is None
    assert _other("", "Bartow", "municipality", "FL", url="https://www.youtube.com/@CityOfBartow") is None


# ── #514: Brooks County GA commission filed under Gordon / Douglas GA ─────────


@pytest.mark.parametrize("name", ["Gordon", "Douglas"])
def test_brooks_county_commission_is_not_a_city(name: str) -> None:
    assert _other(BROOKS_BOC, name, "municipality") == "names_county_government"


def test_brooks_county_commission_fits_brooks_county() -> None:
    assert _other(BROOKS_BOC, "Brooks County", "county") is None


def test_brooks_county_commission_is_not_another_county() -> None:
    assert _other(BROOKS_BOC, "Gordon County", "county") == "names_other_county"


@pytest.mark.parametrize("title", [QUITMAN, QUITMAN_GA])
def test_quitman_council_is_not_douglas(title: str) -> None:
    assert _other(title, "Douglas", "municipality") == "names_other_city"
    assert _other(title, "Quitman", "municipality") is None


# ── Things that must stay allowed ───────────────────────────────────────────


@pytest.mark.parametrize(
    "title,name,jtype,state",
    [
        ("Tuscaloosa County Commission", "Tuscaloosa County", "county", "AL"),
        ("City of Tuscaloosa", "Tuscaloosa", "municipality", "AL"),
        ("City Commission Meeting - 9/3/2026", "Bartow", "municipality", "FL"),
        ("Special City Commission Meeting - Non-Profits", "Bartow", "municipality", "FL"),
        ("Getto Free Press NEWS G.B.R.", "Douglas", "municipality", "GA"),
        ("Valdosta-Lowndes County GA. Before You Ask For MY VOTE", "Lowndes County", "county", "GA"),
        ("Miami-Dade County Board of County Commissioners", "Miami-Dade County", "county", "FL"),
        ("IN THE COUNTY, IN the city", "Gordon", "municipality", "GA"),
        ("Oregon Village Board 2/1/16", "Oregon", "municipality", "WI"),
        ("June 10, 2024 Nevada City Council meeting", "Nevada", "municipality", "IA"),
    ],
)
def test_titles_naming_the_target_or_nothing_pass(title: str, name: str, jtype: str, state: str) -> None:
    assert _other(title, name, jtype, state) is None


def test_other_state_is_flagged() -> None:
    assert _other("Board of Commissioners, Orange County, FL", "Orange County", "county", "CA") == "names_other_state"


def test_named_governments_keeps_hyphenated_county() -> None:
    named = named_governments("Valdosta-Lowndes County and Miami-Dade County")
    assert named.counties == {"valdosta lowndes", "miami dade"}


# ── Loader: never store the jurisdiction's name as the channel's title ──────


def test_real_channel_title_drops_jurisdiction_name_fallback() -> None:
    assert real_channel_title("Bartow County", "Bartow County") is None
    assert real_channel_title("douglas city", "Douglas city") is None
    assert real_channel_title("Unknown Channel", "Gordon") is None
    assert real_channel_title("", "Gordon") is None
    assert real_channel_title("Getto Free Press NEWS G.B.R.", "Douglas city") == "Getto Free Press NEWS G.B.R."


# ── Video-level consistency (the read-only scan) ────────────────────────────


def test_videos_consistently_naming_other_governments_are_flagged() -> None:
    titles = [BROOKS_BOC, QUITMAN, QUITMAN_GA, VALDOSTA, "Church service Feb 2, 2025"]
    hit = channel_videos_name_other_government(titles, jurisdiction_name="Gordon", jurisdiction_type="municipality", state_code="GA")
    assert hit == (5, 4, 4)


def test_own_meetings_are_not_flagged() -> None:
    titles = ["Amendment 3- City of Bartow", "City Commission Meeting - 11/2/2026", "City of Bartow budget", "City of Bartow PSA"]
    assert channel_videos_name_other_government(
        titles, jurisdiction_name="Bartow", jurisdiction_type="municipality", state_code="FL"
    ) is None
    assert channel_videos_name_other_government(
        titles, jurisdiction_name="Bartow County", jurisdiction_type="county", state_code="GA"
    ) == (4, 3, 3)


# ── Wiring: golden-channel gate and name-search discovery ───────────────────


def _catalog_row(**over: object) -> dict:
    row = {
        "youtube_channel_url": "https://www.youtube.com/@CityOfBartow",
        "youtube_channel_id": "UCEjfi-Q9u3GkMC3TVGC-kcQ",
        # loader fallback: the county's own name, not the YouTube title
        "channel_title": "Bartow County",
        "channel_description": "City Commission meetings",
        "discovery_method": "verified_bronze_event_youtube",
        "official_meeting_confidence": 0.95,
        "back_links_to_jurisdiction_website": False,
    }
    row.update(over)
    return row


def test_gate_rejects_city_handle_for_county_on_name_evidence() -> None:
    from scrapers.discovery.youtube_channel_verification import (
        qualifies_for_bronze_jurisdiction_youtube,
        rejection_reason_for_channel,
    )

    kw = dict(
        jurisdiction_type="county",
        jurisdiction_name="Bartow County",
        jurisdiction_state_code="GA",
        jurisdiction_homepage="http://www.bartowga.org",
    )
    assert not qualifies_for_bronze_jurisdiction_youtube(_catalog_row(), **kw)
    assert rejection_reason_for_channel(_catalog_row(), **kw) == "title_names_other_government"


def test_gate_trusts_a_channel_linked_from_the_jurisdiction_site() -> None:
    from scrapers.discovery.youtube_channel_verification import _names_other_government_without_proof

    kw = dict(jurisdiction_type="county", jurisdiction_name="Bartow County", jurisdiction_state_code="GA")
    assert _names_other_government_without_proof(_catalog_row(), **kw) == "names_city_not_county"
    assert _names_other_government_without_proof(_catalog_row(discovery_method="website_scrape"), **kw) is None
    assert _names_other_government_without_proof(_catalog_row(back_links_to_jurisdiction_website=True), **kw) is None


def test_api_name_search_drops_hits_naming_another_government(monkeypatch: pytest.MonkeyPatch) -> None:
    from scrapers.youtube.youtube_channel_discovery import YouTubeChannelDiscovery

    hits = [
        {"channel_url": "https://www.youtube.com/@CityOfBartow", "channel_id": "UCEjfi-Q9u3GkMC3TVGC-kcQ",
         "channel_title": "City of Bartow", "video_count": 80, "discovery_method": "youtube_api"},
        {"channel_url": "https://www.youtube.com/channel/UCcounty0000000000000", "channel_id": "UCcounty0000000000000",
         "channel_title": "Bartow County Government", "video_count": 40, "discovery_method": "youtube_api"},
    ]

    async def fake_search(self, city_name, state_code):  # noqa: ANN001
        return hits

    monkeypatch.setattr(YouTubeChannelDiscovery, "_generate_handle_patterns", lambda self, *a, **k: [])
    monkeypatch.setattr(YouTubeChannelDiscovery, "_search_youtube_api", fake_search)

    async def run() -> list[dict]:
        d = YouTubeChannelDiscovery(youtube_api_key="test-key")
        try:
            return await d.discover_channels(None, "GA", county_name="Bartow County")
        finally:
            await d.close()

    found = asyncio.run(run())
    assert [c["channel_id"] for c in found] == ["UCcounty0000000000000"]


# ── #1854: Channel description place-phrase & website host signals ───────────


def _sample_index():
    return build_jurisdiction_index(
        [
            JurisdictionRef("covington_1320064", "Covington", "city", "GA", "http://www.cityofcovington.org/"),
            JurisdictionRef("covington_5315290", "Covington", "city", "WA", "https://covingtonwa.gov"),
            JurisdictionRef("bartow_13015", "Bartow County", "county", "GA", "http://www.bartowga.org"),
            JurisdictionRef("bartow_1203675", "Bartow", "city", "FL", "https://www.cityofbartow.net"),
            JurisdictionRef("cobb_13067", "Cobb County", "county", "GA", "https://www.cobbcounty.org"),
            JurisdictionRef("cary_3710740", "Cary", "town", "NC", "https://www.carync.gov"),
        ]
    )


def test_extract_description_place_claims_city_town_county() -> None:
    assert extract_description_place_claims("News from the City of Covington, WA") == [
        DescriptionPlaceClaim(kind="city", place="covington", state_code="WA", evidence="City of Covington, WA")
    ]
    assert extract_description_place_claims("Official channel for the Town of Cary, North Carolina.") == [
        DescriptionPlaceClaim(kind="town", place="cary", state_code="NC", evidence="Town of Cary, North Carolina")
    ]
    assert extract_description_place_claims("Bartow County, GA Board of Commissioners") == [
        DescriptionPlaceClaim(kind="county", place="bartow", state_code="GA", evidence="Bartow County, GA")
    ]
    assert extract_description_place_claims("County of Cobb, GA") == [
        DescriptionPlaceClaim(kind="county", place="cobb", state_code="GA", evidence="County of Cobb, GA")
    ]
    assert extract_description_place_claims("City of Bartow meetings") == [
        DescriptionPlaceClaim(kind="city", place="bartow", state_code="", evidence="City of Bartow")
    ]
    assert extract_description_place_claims("City of Pharr's official channel") == [
        DescriptionPlaceClaim(kind="city", place="pharr", state_code="", evidence="City of Pharr's")
    ]
    assert extract_description_place_claims("meetings of Lawrence County") == [
        DescriptionPlaceClaim(kind="county", place="lawrence", state_code="", evidence="Lawrence County")
    ]


def test_evaluate_channel_says_covington_wa_filed_under_ga_disagrees_and_suggests_wa() -> None:
    idx = _sample_index()
    res = evaluate_channel_says(
        filed_jurisdiction_id="covington_1320064",
        jurisdiction_name="Covington",
        jurisdiction_type="city",
        state_code="GA",
        channel_description="News from the City of Covington, WA",
        channel_external_links=[{"title": "Website", "url": "https://covingtonwa.gov"}],
        jurisdiction_index=idx,
    )
    assert res["channel_says"] == "disagrees"
    assert res["channel_says_jurisdiction_id"] == "covington_5315290"
    assert "covingtonwa.gov" in (res["channel_says_evidence"] or "")


def test_evaluate_channel_says_agrees_on_matching_description_or_subdomain_host() -> None:
    idx = _sample_index()
    res_desc = evaluate_channel_says(
        filed_jurisdiction_id="covington_5315290",
        jurisdiction_name="Covington",
        jurisdiction_type="city",
        state_code="WA",
        channel_description="News from the City of Covington, WA",
        jurisdiction_index=idx,
    )
    assert res_desc == {
        "channel_says": "agrees",
        "channel_says_jurisdiction_id": "covington_5315290",
        "channel_says_evidence": "City of Covington, WA",
    }

    res_sub = evaluate_channel_says(
        filed_jurisdiction_id="cobb_13067",
        jurisdiction_name="Cobb County",
        jurisdiction_type="county",
        state_code="GA",
        channel_external_links=[{"title": "Meetings", "url": "https://meetings.cobbcounty.org"}],
        jurisdiction_index=idx,
    )
    assert res_sub == {
        "channel_says": "agrees",
        "channel_says_jurisdiction_id": "cobb_13067",
        "channel_says_evidence": "https://meetings.cobbcounty.org",
    }


def test_evaluate_channel_says_gov_host_without_website_url_in_index() -> None:
    idx = build_jurisdiction_index(
        [
            JurisdictionRef("covington_1320064", "Covington", "city", "GA", None),
            JurisdictionRef("covington_5315290", "Covington", "city", "WA", None),
        ]
    )
    assert [j.jurisdiction_id for j in match_host_to_jurisdictions("covingtonwa.gov", idx)] == ["covington_5315290"]
    res = evaluate_channel_says(
        filed_jurisdiction_id="covington_1320064",
        jurisdiction_name="Covington",
        jurisdiction_type="city",
        state_code="GA",
        channel_description="Visit covingtonwa.gov for agendas",
        jurisdiction_index=idx,
    )
    assert res["channel_says"] == "disagrees"
    assert res["channel_says_jurisdiction_id"] == "covington_5315290"
    assert res["channel_says_evidence"] == "covingtonwa.gov"


def test_evaluate_channel_says_silent_and_ambiguous_cases() -> None:
    idx = _sample_index()
    assert evaluate_channel_says(
        filed_jurisdiction_id="covington_1320064",
        jurisdiction_name="Covington",
        jurisdiction_type="city",
        state_code="GA",
        channel_description="Regular council meetings every Tuesday.",
        channel_external_links=[{"title": "FB", "url": "https://facebook.com/covington"}],
        jurisdiction_index=idx,
    ) == {
        "channel_says": "silent",
        "channel_says_jurisdiction_id": None,
        "channel_says_evidence": None,
    }

    ambiguous = evaluate_channel_says(
        filed_jurisdiction_id="bartow_13015",
        jurisdiction_name="Bartow County",
        jurisdiction_type="county",
        state_code="GA",
        channel_description="Official channel for the City of Bartow",
        jurisdiction_index=idx,
    )
    assert ambiguous["channel_says"] == "disagrees"
    assert ambiguous["channel_says_jurisdiction_id"] is None
    assert ambiguous["channel_says_evidence"] == "City of Bartow"

