"""#2767: the places a saved directory page's links name, as the dbt match would name them. Test-only places."""

from __future__ import annotations

from ingestion.state_directories.saved_page_matches import Place, match_places

URL = "https://directory.example/members"
PLACES = [
    Place("baldwin_county_zz", "Baldwin", "county"),
    Place("foley_zz", "Foley", "city"),
    Place("twin_city_zz", "Twin", "city"),
    Place("twin_town_zz", "Twin", "town"),
    Place("afton_town_zz", "Afton", "town"),
    Place("afton_city_zz", "Afton", "city"),
    Place("solo_town_zz", "Solo", "town"),
    Place("dup1_zz", "Dupe", "city"),
    Place("dup2_zz", "Dupe", "city"),
]


def _ids(html: str) -> list[str]:
    return [m.jurisdiction_id for m in match_places(html, URL, "ZZ", PLACES)]


def test_names_with_their_kind_words_match_one_place():
    html = (
        "<a href='https://baldwincounty.example/'>Baldwin County</a>"
        "<a href='https://foley.example/'>City of Foley</a>"
        "<a href='https://solo.example/'>Solo</a>"
    )
    assert _ids(html) == ["baldwin_county_zz", "foley_zz", "solo_town_zz"]


def test_a_city_is_preferred_over_a_town_and_a_township_hint_picks_the_town():
    assert _ids("<a href='https://twin.example/'>Twin</a>") == ["twin_city_zz"]
    assert _ids("<a href='https://afton.example/'>Afton Township</a>") == [
        "afton_town_zz"
    ]


def test_ambiguous_social_onsite_short_and_document_links_are_left_out():
    html = (
        "<a href='https://dupe.example/'>Dupe</a>"  # two cities named Dupe
        "<a href='https://www.facebook.com/foley'>Foley</a>"
        "<a href='/foley'>Foley</a>"  # the directory's own site
        "<a href='https://foley.example/budget.pdf'>Foley</a>"
        "<a href='https://x.example/'>Fo</a>"
    )
    assert _ids(html) == []


def test_one_row_per_place_sorted_by_name():
    html = "<a href='https://foley.example/'>Foley</a><a href='https://foley2.example/'>Town of Foley</a><a href='https://baldwin.example/'>Baldwin County</a>"
    out = match_places(html, URL, "ZZ", PLACES)
    assert [(m.name, m.link_url) for m in out] == [
        ("Baldwin", "https://baldwin.example/"),
        ("Foley", "https://foley.example/"),
    ]


def test_a_jurisdiction_named_township_keys_as_the_dbt_model_keys_it():
    # dbt's jur CTE keeps a trailing "township" on the jurisdiction's name; an anchor "Afton Township" drops it.
    places = [Place("afton_twp_zz", "Afton Township", "town")]
    assert (
        match_places(
            "<a href='https://a.example/'>Afton Township</a>", URL, "ZZ", places
        )
        == []
    )
