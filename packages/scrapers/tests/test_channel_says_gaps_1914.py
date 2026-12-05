"""channel_says: location mentions and own-name hosts don't contradict the filing (#1914).

Pure: no network, no database. Cases are verbatim from the 2026-12-04 scan.
"""

from __future__ import annotations

from scrapers.discovery.channel_government_mismatch import (
    JurisdictionRef,
    build_jurisdiction_index,
    evaluate_channel_says,
)

IDX = build_jurisdiction_index(
    JurisdictionRef(*j)
    for j in [
        ("covington_01039", "Covington County", "county", "AL", None),
        ("covington_5315290", "Covington", "municipality", "WA", None),
        ("chatham_1712567", "Chatham", "municipality", "IL", None),
        ("sangamon_17167", "Sangamon County", "county", "IL", None),
        ("boston_2507000", "Boston", "municipality", "MA", None),
        ("suffolk_25025", "Suffolk County", "county", "MA", "https://www.boston.gov/"),
        ("pasadena_0656000", "Pasadena", "municipality", "CA", None),
        ("pasadena_4856000", "Pasadena", "municipality", "TX", None),
        ("orange_51137", "Orange County", "county", "VA", None),
        ("orange_5159600", "Orange", "municipality", "VA", None),
    ]
)


def _says(jid: str, name: str, jtype: str, state: str, description: str = "", links=None) -> dict:
    return evaluate_channel_says(
        filed_jurisdiction_id=jid,
        jurisdiction_name=name,
        jurisdiction_type=jtype,
        state_code=state,
        channel_description=description,
        channel_external_links=links,
        jurisdiction_index=IDX,
    )


def test_location_mention_does_not_disagree() -> None:
    r = _says("chatham_1712567", "Chatham", "municipality", "IL", "Chatham is a village in Sangamon County, Illinois.")
    assert r["channel_says"] != "disagrees"


def test_ownership_phrase_still_disagrees() -> None:
    r = _says("orange_5159600", "Orange", "municipality", "VA", "This is the official YouTube Channel of Orange County, Virginia.")
    assert r["channel_says"] == "disagrees"
    assert r["channel_says_jurisdiction_id"] == "orange_51137"


def test_host_with_the_filed_places_name_agrees() -> None:
    r = _says("boston_2507000", "Boston", "municipality", "MA", links=[{"url": "https://www.boston.gov/"}])
    assert r["channel_says"] == "agrees"


def test_host_with_another_state_code_still_disagrees() -> None:
    r = _says(
        "pasadena_0656000", "Pasadena", "municipality", "CA",
        "Official account for the City of Pasadena,TX", [{"url": "https://www.pasadenatx.gov"}],
    )
    assert r["channel_says"] == "disagrees"
    assert r["channel_says_jurisdiction_id"] == "pasadena_4856000"


def test_covington_still_moves_to_washington() -> None:
    r = _says("covington_01039", "Covington County", "county", "AL", "News from the City of Covington, WA")
    assert (r["channel_says"], r["channel_says_jurisdiction_id"]) == ("disagrees", "covington_5315290")


def test_located_in_after_own_city_name_is_a_mention() -> None:
    r = _says("chatham_1712567", "Chatham", "municipality", "IL",
              "The City of Chatham is located in Sangamon County, Illinois.")
    assert r["channel_says"] != "disagrees"


def test_state_agency_host_is_ignored() -> None:
    r = _says("boston_2507000", "Boston", "municipality", "MA", links=[{"url": "https://www.mass.gov/orgs/massdot"}])
    assert r["channel_says"] == "silent"
