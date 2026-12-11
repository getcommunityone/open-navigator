"""#3199: parsing a pasted Google News page, and matching places by code rules. No database, no network."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from ingestion.news.paste import (
    NOTE_NO_DATE,
    Place,
    PlaceIndex,
    headline_search_url,
    match_place,
    news_search_url,
    normalise_headline,
    parse_age,
    parse_paste,
    paste_story_id,
    topic_keyword,
)

FIXTURE = (
    Path(__file__).parent
    / "fixtures"
    / "news"
    / "google_news_paste_data_centers_al_2026_12_11.txt"
)
PASTED_AT = datetime(2026, 12, 11, 18, 0, tzinfo=UTC)

# A slice of Alabama's government places from public.jurisdictions (ids as in the warehouse), plus look-alikes the
# rules must not pick: Huntsville (a dateline), Tuskegee (Tuskegee Airmen) and Auburn (Auburn football).
AL_PLACES = [
    Place("lowndes_01085", "Lowndes County", "county"),
    Place("walker_01127", "Walker County", "county"),
    Place("opelika_0157048", "Opelika", "city"),
    Place("huntsville_0137000", "Huntsville", "city"),
    Place("tuskegee_0177304", "Tuskegee", "city"),
    Place("auburn_0103076", "Auburn", "city"),
    Place("jasper_0138416", "Jasper", "city"),
]


@pytest.fixture(scope="module")
def parsed():
    return parse_paste(FIXTURE.read_text(encoding="utf-8"), PASTED_AT)


def test_owner_paste_has_ten_stories_in_page_order(parsed):
    assert len(parsed.stories) == 10
    assert [s.publisher for s in parsed.stories] == [
        "AL.com",
        "Alabama Reflector",
        "NBC News",
        "1819 News",
        "wvtm",
        "The New York Review of Books",
        "rocketcitynow.com",
        "www.marketplace.org",
        "Alabama Daily News",
        "Tuscaloosa Thread",
    ]
    assert [s.position for s in parsed.stories] == list(range(1, 11))
    first = parsed.stories[0]
    assert (
        first.title
        == "‘Far from the finish line’: Alabama city, developer field data center questions"
    )
    assert first.snippet.startswith(
        "Breland Companies wants to create a new tech park in Opelika"
    )


def test_search_box_and_google_tabs_are_skipped(parsed):
    assert parsed.skipped_lines == [
        "data centers alabama",
        "AI Mode",
        "All",
        "Images",
        "News",
        "Maps",
        "Forums",
        "Videos",
        "More",
        "Tools",
    ]
    assert not any(s.publisher in ("AI Mode", "News", "Tools") for s in parsed.stories)


def test_relative_ages_count_back_from_the_paste(parsed):
    by_pub = {s.publisher: s for s in parsed.stories}
    assert by_pub["AL.com"].story_at == PASTED_AT - timedelta(hours=1)
    assert by_pub["NBC News"].story_at == PASTED_AT - timedelta(days=4)
    assert by_pub["www.marketplace.org"].story_at == PASTED_AT - timedelta(weeks=3)
    assert by_pub["The New York Review of Books"].age_text == "22 hours ago"
    assert all(s.story_at_precision == "about" for s in parsed.stories[:9])


def test_cut_off_last_story_is_kept_with_no_date_and_a_note(parsed):
    last = parsed.stories[-1]
    assert (
        last.title
        == "Walker County Approves $6 Billion Data Center At Heritage Industrial Park"
    )
    assert (
        last.story_at is None
        and last.story_at_precision is None
        and last.age_text is None
    )
    assert last.notes == [NOTE_NO_DATE]
    assert all(not s.notes for s in parsed.stories[:9])


def test_places_by_code_rules(parsed):
    index = PlaceIndex(AL_PLACES)
    got = {s.publisher: match_place(s.title, s.snippet, index) for s in parsed.stories}
    assert (got["AL.com"].jurisdiction_id, got["AL.com"].field) == (
        "opelika_0157048",
        "snippet",
    )
    assert (
        got["Alabama Reflector"].jurisdiction_id,
        got["Alabama Reflector"].field,
    ) == ("lowndes_01085", "title")
    assert got["NBC News"].jurisdiction_id == "lowndes_01085"
    assert got["wvtm"].jurisdiction_id == "walker_01127"
    assert got["The New York Review of Books"].jurisdiction_id == "lowndes_01085"
    assert got["Tuscaloosa Thread"].matched_text == "Walker County"
    # "HUNTSVILLE, Ala. —" is a dateline and "Tuskegee Airmen" a unit: the story stays state-level.
    assert got["rocketcitynow.com"] is None
    # "Alabama and Auburn football games" names a team, not the city of Auburn.
    assert got["Alabama Daily News"] is None
    assert got["1819 News"] is None and got["www.marketplace.org"] is None


def test_headline_place_wins_over_snippet_place():
    index = PlaceIndex(AL_PLACES)
    m = match_place(
        "Jasper weighs a data center", "Walker County leaders met on Tuesday.", index
    )
    assert (m.jurisdiction_id, m.field) == ("jasper_0138416", "title")


def test_a_name_shared_by_two_places_is_never_guessed():
    index = PlaceIndex(
        [Place("a_1", "Springfield", "city"), Place("b_2", "Springfield", "town")]
    )
    assert index.ambiguous == ["Springfield"]
    assert match_place("Springfield approves data center", None, index) is None


def test_a_common_word_followed_by_phone_or_home_is_not_the_place():
    index = PlaceIndex([Place("mobile_1", "Mobile", "city")])
    assert (
        match_place("Mobile phone towers near data center draw complaints", None, index)
        is None
    )
    assert (
        match_place("Mobile council weighs data center", None, index).jurisdiction_id
        == "mobile_1"
    )


def test_matching_is_whole_word_and_case_sensitive():
    index = PlaceIndex(
        [Place("union_1", "Union", "city"), Place("opp_1", "Opp", "city")]
    )
    assert (
        match_place("Workers union backs data center", "opposition grows", index)
        is None
    )
    assert match_place("Union council votes", None, index).jurisdiction_id == "union_1"


@pytest.mark.parametrize(
    ("line", "precision", "expected"),
    [
        ("1 hour ago", "about", PASTED_AT - timedelta(hours=1)),
        ("3 weeks ago", "about", PASTED_AT - timedelta(days=21)),
        ("4 days ago", "about", PASTED_AT - timedelta(days=4)),
        ("15 mins ago", "about", PASTED_AT - timedelta(minutes=15)),
        ("a month ago", "about", PASTED_AT - timedelta(days=30)),
        ("Yesterday", "about", PASTED_AT - timedelta(days=1)),
        ("Dec 3, 2025", "day", datetime(2025, 12, 3, tzinfo=UTC)),
        ("3 Dec 2025", "day", datetime(2025, 12, 3, tzinfo=UTC)),
        ("2025-12-03", "day", datetime(2025, 12, 3, tzinfo=UTC)),
        ("12/3/2025", "day", datetime(2025, 12, 3, tzinfo=UTC)),
    ],
)
def test_parse_age(line, precision, expected):
    age = parse_age(line, PASTED_AT)
    assert age is not None and age.precision == precision and age.story_at == expected


@pytest.mark.parametrize(
    "line", ["AL.com", "Walker County leaders", "Feb 30, 2025", "Smarch 3, 2025", "."]
)
def test_not_an_age(line):
    assert parse_age(line, PASTED_AT) is None


def test_a_middle_block_with_no_age_is_skipped_not_guessed():
    text = "Pub A\nHeadline A\nSnippet A\n.\n2 days ago\n\nstray words\n\nPub B\nHeadline B\n.\n3 days ago\n"
    p = parse_paste(text, PASTED_AT)
    assert [s.title for s in p.stories] == ["Headline A", "Headline B"]
    assert p.skipped_lines == ["stray words"]


def test_empty_paste():
    p = parse_paste("", PASTED_AT)
    assert p.stories == [] and p.skipped_lines == []


def test_keys_and_links():
    assert (
        normalise_headline("‘Far from the finish line’: Alabama!")
        == "far from the finish line alabama"
    )
    assert paste_story_id("data-centers", "AL.com", "A  Headline!") == paste_story_id(
        "data-centers", "al com", "a headline"
    )
    assert paste_story_id("data-centers", "AL.com", "A") != paste_story_id(
        "guns", "AL.com", "A"
    )
    url = headline_search_url("Walker County Approves $6 Billion Data Center")
    assert url.startswith(
        "https://www.google.com/search?q=%22Walker+County"
    ) and url.endswith("%22")
    assert (
        news_search_url("data centers alabama")
        == "https://www.google.com/search?tbm=nws&q=data+centers+alabama"
    )


def test_topic_keyword_prefers_the_longest_phrase():
    kws = ["data center", "data centers", "hyperscale"]
    assert topic_keyword("Talks Data Centers, memorial", kws) == "Data Centers"
    assert topic_keyword("An Alabama county prepares", kws) is None
