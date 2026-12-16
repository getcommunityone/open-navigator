"""Discover keeps a search hit only when it is shown to be the place's own channel (#3905).

The refused cases are what the Georgia run of 2026-12-15 saved.
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from scrapers.youtube import load_missing_county_channels as mod


def _pick(title: str, place: str, *, jtype: str = "municipality", site: str = "", rejected=None, **extra: Any) -> dict:
    channel = {
        "channel_id": "UC1",
        "channel_url": "https://www.youtube.com/channel/UC1",
        "channel_title": title,
        "discovery_method": "youtube_api",
        **extra,
    }
    return mod.choose_searched_channel(
        [channel],
        jurisdiction_name=place,
        jurisdiction_type=jtype,
        state_code="GA",
        website_url=site,
        rejected_out=rejected,
    )


@pytest.mark.parametrize(
    ("title", "place"),
    [
        ("Jake Paul", "Santa Claus"),
        ("Matt Walsh", "Shiloh"),
        ("Daily Dose Of Internet", "Redan"),
        ("Cobb County Government", "Register"),
        ("UGA School of Public & International Affairs", "Rutledge"),
        ("Roopville Road Baptist Church", "Roopville"),
        ("Long Island Audit", "Rochelle"),
        ("City of Richmond, GA", "Richmond Hill"),
        ("City of Shiloh, Illinois", "Shiloh"),
        ("City of Shiloh", "Shiloh"),
    ],
)
def test_a_channel_not_shown_to_be_the_places_own_is_refused(title: str, place: str) -> None:
    rejected: list[dict[str, Any]] = []
    assert _pick(title, place, rejected=rejected) == {}
    assert rejected[0]["reason"]


@pytest.mark.parametrize(
    ("title", "place"),
    [("City of Richmond Hill, GA", "Richmond Hill"), ("City of Sky Valley, Georgia", "Sky Valley")],
)
def test_a_title_naming_the_government_and_its_state_is_kept(title: str, place: str) -> None:
    assert _pick(title, place)["channel_id"] == "UC1"


def test_a_title_naming_the_place_is_kept_when_the_channel_gives_its_website() -> None:
    kept = _pick(
        "City of Senoia Meetings",
        "Senoia",
        site="https://www.senoia.com",
        discovery_method="domain_search",
        domain_in_description=True,
    )
    assert kept["channel_id"] == "UC1"


def test_a_church_that_mentions_the_towns_website_is_refused() -> None:
    assert _pick("Park Avenue Church", "Remerton", discovery_method="domain_search", domain_in_description=True) == {}


def test_a_description_with_the_towns_website_or_state_is_enough_with_the_name() -> None:
    about = "Official channel. www.cityofshiloh.gov"
    assert _pick("City of Shiloh", "Shiloh", site="https://cityofshiloh.gov/", channel_description=about)
    assert _pick("City of Shiloh", "Shiloh", channel_description="Meetings of the city council, Shiloh, Georgia")
    assert _pick("City of Shiloh", "Shiloh", site="https://shiloh.gov", channel_description="see notshiloh.gov") == {}


@pytest.mark.parametrize(
    ("state", "about"),
    [
        ("OR", "Join us or watch"),
        ("IN", "Meetings in the city"),
        ("ME", "let me know"),
        ("OK", "ok great"),
        ("HI", "hi everyone"),
        ("KS", "Shiloh, Arkansas"),
        ("VA", "Shiloh, West Virginia"),
    ],
)
def test_an_ordinary_word_is_not_a_state(state: str, about: str) -> None:
    channel = {"channel_title": "City of Shiloh", "channel_url": "u", "channel_description": about}
    kwargs = {"jurisdiction_name": "Shiloh", "jurisdiction_type": "municipality", "website_url": ""}
    assert mod.choose_searched_channel([channel], state_code=state, **kwargs) == {}


@pytest.mark.parametrize(
    "title", ["Pike County Sheriff's Office GA", "Pike County Schools, GA", "Pike County Library, Georgia"]
)
def test_another_body_with_the_countys_name_is_refused(title: str) -> None:
    assert _pick(title, "Pike County", jtype="county") == {}


@pytest.mark.parametrize(
    ("title", "place", "jtype"),
    [
        ("Rome GA City Government", "Rome", "municipality"),
        ("Sky Valley Georgia City", "Sky Valley", "municipality"),
        ("Athens-Clarke County Unified Government, GA", "Athens-Clarke County", "county"),
    ],
)
def test_the_place_its_state_and_government_words_are_enough(title: str, place: str, jtype: str) -> None:
    assert _pick(title, place, jtype=jtype)["channel_id"] == "UC1"


def test_the_place_and_state_alone_are_not_enough() -> None:
    assert _pick("Rome Georgia", "Rome") == {}


def test_a_name_written_without_spaces_is_read() -> None:
    assert _pick("CityOfStatham", "Statham", channel_description="Statham, GA")
    assert _pick("EffinghamCountyGA", "Effingham County", jtype="county", channel_description="Georgia")
    assert _pick("EffinghamCountyGA", "Rincon", channel_description="Georgia") == {}


@pytest.mark.parametrize("method", ["website_scrape", "website_embed", "domain_search+website_scrape"])
def test_a_channel_on_the_places_own_website_is_kept(method: str) -> None:
    assert _pick("Home", "Woodstock", discovery_method=method)["channel_id"] == "UC1"


def test_discover_tries_the_next_candidate_and_records_the_refused_one(monkeypatch: pytest.MonkeyPatch) -> None:
    hits = [
        {"channel_id": "UCbad", "channel_url": "u/bad", "channel_title": "Jake Paul", "discovery_method": "youtube_api"},
        {
            "channel_id": "UCgood",
            "channel_url": "u/good",
            "channel_title": "City of Sky Valley, Georgia",
            "discovery_method": "youtube_api",
        },
    ]

    class Fake:
        api_calls_skipped = 0

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_a):
            return False

        async def discover_channels(self, **_kw: Any) -> list[dict[str, Any]]:
            return hits

    monkeypatch.setattr(mod, "YouTubeChannelDiscovery", Fake)
    rows = [{"jurisdiction_id": "x", "geoid": "1", "county_name": "Sky Valley", "jurisdiction_type": "municipality"}]
    [row] = asyncio.run(mod.discover_channels(rows, "GA"))
    assert row["channel_id"] == "UCgood"
    assert "Jake Paul" in row["rejected_candidates"]


@pytest.mark.parametrize("entity", ["counties", "municipalities"])
def test_places_with_no_government_are_never_queued(entity: str) -> None:
    sql = mod.missing_jurisdictions_sql(entity=entity, with_cohort=False, recheck_after_days=60)
    assert "COALESCE(j.funcstat, '') NOT IN ('S', 'I', 'N')" in sql
