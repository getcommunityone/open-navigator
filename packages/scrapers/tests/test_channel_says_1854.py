"""A channel's own description and website settle which government it belongs to (#1854).

Descriptions are verbatim from the YouTube Data API (fetched 2026-12-04). Pure: no
network, no database; the jurisdiction list is a small hand-made index.
"""

from __future__ import annotations

from scrapers.discovery.channel_says import (
    JurisdictionIndex,
    channel_says,
    description_signals,
)
from scrapers.youtube.channel_about_fetch import (
    links_from_description,
    parse_channels_response,
)

IDX = JurisdictionIndex.build(
    [
        ("covington_01039", "Covington County", "county", "AL"),
        ("covington_5315290", "Covington", "municipality", "WA"),
        ("covington_1319700", "Covington", "municipality", "GA"),
        ("chico_0613014", "Chico", "municipality", "CA"),
        ("chino_0613210", "Chino", "municipality", "CA"),
        ("chatham_1712567", "Chatham", "municipality", "IL"),
        ("sangamon_17167", "Sangamon County", "county", "IL"),
        ("norfolk_25021", "Norfolk County", "county", "MA"),
        ("norfolk_2502146050", "Norfolk", "township", "MA"),
        ("boston_2507000", "Boston", "municipality", "MA"),
        ("suffolk_25025", "Suffolk County", "county", "MA"),
        ("pasadena_0656000", "Pasadena", "municipality", "CA"),
        ("pasadena_4856000", "Pasadena", "municipality", "TX"),
    ],
    [("suffolk_25025", "https://www.boston.gov/"), ("chino_0613210", "https://www.cityofchino.org")],
)


def test_covington_description_moves_the_channel_to_covington_wa() -> None:
    says = channel_says(
        "News from the City of Covington, WA", [], jurisdiction_id="covington_01039", idx=IDX
    )
    assert says["status"] == "disagrees"
    assert says["jurisdiction_id"] == "covington_5315290"
    assert says["evidence"] == ["News from the City of Covington, WA"]


def test_bare_gov_domain_is_a_signal_too() -> None:
    says = channel_says("Watch meetings at covingtonwa.gov", [], jurisdiction_id="covington_01039", idx=IDX)
    assert says["status"] == "disagrees" and says["jurisdiction_id"] == "covington_5315290"


def test_owner_phrase_for_another_city_in_the_same_state() -> None:
    says = channel_says("This is the official channel for the City of Chino, CA.", [], jurisdiction_id="chico_0613014", idx=IDX)
    assert (says["status"], says["jurisdiction_id"]) == ("disagrees", "chino_0613210")


def test_a_location_mention_does_not_contradict_the_filing() -> None:
    says = channel_says(
        "Chatham is a village in Sangamon County, Illinois.", [], jurisdiction_id="chatham_1712567", idx=IDX
    )
    assert says["status"] in ("agrees", "silent")
    assert says["jurisdiction_id"] is None


def test_county_of_picks_the_county_not_the_same_named_town() -> None:
    sig = description_signals("YouTube Channel for the County of Norfolk, MA", IDX)
    assert sig[0]["jurisdiction_id"] == "norfolk_25021"


def test_host_that_names_the_filed_city_agrees_even_if_listed_for_the_county() -> None:
    says = channel_says("", [{"url": "https://www.boston.gov/", "title": "x"}], jurisdiction_id="boston_2507000", idx=IDX)
    assert says["status"] == "agrees"


def test_host_with_another_state_code_does_not_agree() -> None:
    says = channel_says(
        "Official account for the City of Pasadena,TX", [{"url": "https://www.pasadenatx.gov", "title": "x"}],
        jurisdiction_id="pasadena_0656000", idx=IDX,
    )
    assert (says["status"], says["jurisdiction_id"]) == ("disagrees", "pasadena_4856000")


def test_website_host_from_the_jurisdiction_list() -> None:
    says = channel_says("", ["https://cityofchino.org/meetings"], jurisdiction_id="chico_0613014", idx=IDX)
    assert (says["status"], says["jurisdiction_id"]) == ("disagrees", "chino_0613210")


def test_no_place_in_the_text_is_silent() -> None:
    assert channel_says("Welcome to our channel!", [], jurisdiction_id="chico_0613014", idx=IDX)["status"] == "silent"


def test_links_from_description_full_and_bare() -> None:
    links = links_from_description("Visit https://www.covingtonwa.gov/ or covingtonwa.gov, and https://x.com/cov.")
    assert [l["url"] for l in links] == ["https://www.covingtonwa.gov/", "https://x.com/cov"]


def test_parse_channels_response() -> None:
    payload = {
        "items": [
            {"id": "UC1zQfSYkxwPLKGk-qDSjlvw", "snippet": {"title": "cityofcovington",
             "description": "News from the City of Covington, WA"}},
            {"id": "UCempty", "snippet": {"title": "x"}, "brandingSettings": {"channel": {"description": "  "}}},
        ]
    }
    out = parse_channels_response(payload)
    assert out["UC1zQfSYkxwPLKGk-qDSjlvw"]["description"] == "News from the City of Covington, WA"
    assert out["UCempty"]["description"] == "" and out["UCempty"]["links"] == []
