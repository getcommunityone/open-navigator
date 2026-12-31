"""One choice at a time on Reels (#5589): a theme, a place, a state, a meeting or words. The DB layer is mocked: the rows
are test stand-ins, and every name and street in them is made up."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import pytest

from api import privacy_redaction, reel_search
from api.reel_search import is_match, matched_text, search_words
from api.routes import reel_map, reels
from tests.test_api_reels_5432 import (  # noqa: F401  (``_no_officials_load`` is an autouse fixture)
    DECISIONS,
    SAFE,
    _Conn,
    _get,
    _no_officials_load,
    _row,
)

NEWEST = "ORDER BY c.meeting_date DESC NULLS LAST, c.meeting_clip_number, c.reel_id"


@pytest.fixture(autouse=True)
def _nothing_filtered_yet(monkeypatch):
    monkeypatch.setattr(reel_search, "_served", {"officials": None, "clips": {}})


def _search(monkeypatch, rows, q, **params):
    # The count SQL would answer with every clip; the total has to be the matches.
    conn = _Conn(rows, total=len(rows))
    return conn, _get(monkeypatch, conn, q=q, **params).json()


def test_a_state_filters_the_clips_and_their_count(monkeypatch) -> None:
    conn = _Conn([_row()], total=505)
    body = _get(monkeypatch, conn, state="AL", limit=3).json()
    (count_sql, count_params), (sql, params) = conn.calls
    for text in (count_sql, sql):
        assert "c.state_code = $1::text" in text and SAFE in text
    assert NEWEST in sql
    assert count_params == ("AL", DECISIONS) and params == ("AL", DECISIONS, 3, 0)
    assert (body["state"], body["total"]) == ("AL", 505)


def test_a_meeting_plays_in_the_order_it_happened(monkeypatch) -> None:
    conn = _Conn([_row()], total=9)
    body = _get(monkeypatch, conn, meeting=7).json()
    (count_sql, count_params), (sql, params) = conn.calls
    assert "c.event_meeting_id = $1::int" in count_sql and SAFE in count_sql
    assert "ORDER BY c.window_start_seconds, c.reel_id LIMIT $3 OFFSET $4" in sql
    assert count_params == (7, DECISIONS) and params == (7, DECISIONS, 12, 0)
    assert (body["meeting"], body["total"]) == (7, 9)


@pytest.mark.parametrize(
    "params",
    [{"state": "al"}, {"state": "ALA"}, {"state": ""}, {"meeting": 0}, {"meeting": "x"}, {"meeting": 2**31}, {"q": "a"}, {"q": "x" * 81}],
)
def test_a_value_out_of_shape_is_rejected(monkeypatch, params) -> None:
    conn = _Conn()
    assert _get(monkeypatch, conn, **params).status_code == 422
    assert conn.calls == []


def test_the_list_and_the_topic_map_count_the_same_clips() -> None:
    """The number on a topic, a place or a state is the list's own total: one table, one filter, one join for the theme."""
    for sql in (reel_map._themes_sql(False), reel_map._towns_sql(False, False), reel_map._MEETING_SQL, reel_map._TOWN_MEETINGS_SQL):
        assert "FROM reel c" in sql and SAFE in sql
    for asked in ({"theme": "Parks"}, {"place": "a_1"}, {"state": "AL"}, {"meeting": 7}):
        count_sql, items_sql, _ = reels._queries(None, **{"place": None, **asked})
        assert count_sql.split(" WHERE ")[0].startswith("SELECT count(*) FROM reel c") and SAFE in count_sql
        source, where = count_sql.removeprefix("SELECT count(*) ").split(f" WHERE {SAFE}", 1)
        # The list adds only the decision's latest reading (a left join of at most one row), so it lists what is counted.
        assert f"{source}{reels._DECISION_LATERAL} WHERE {SAFE}{where} ORDER BY " in items_sql
    assert reels.THEME_JOIN in reels._queries(None, None, "Parks")[0] and reels.THEME_JOIN in reel_map._themes_sql(False)


# --- search ---------------------------------------------------------------------------------------------------------


def test_a_search_counts_and_pages_only_what_matches_newest_first(monkeypatch) -> None:
    rows = [_row(f"d{i}", headline=f"Rezoning item {i} approved") for i in range(3)] + [_row("no", headline="Budget approved")]
    conn, body = _search(monkeypatch, rows, "rezoning", limit=2, offset=1)
    ((sql, params),) = conn.calls
    # Every clip is read once, newest meeting first, and the page is cut from the matches.
    assert NEWEST in sql and params == (DECISIONS, None, 0) and "rezoning" not in sql
    assert (body["total"], body["q"], body["limit"], body["offset"]) == (3, "rezoning", 2, 1)
    assert [i["event_decision_id"] for i in body["items"]] == ["d1", "d2"]
    assert body["items"][0]["matched_text"] == "<mark>Rezoning</mark> item 1 approved"


def test_the_sentence_is_shown_only_when_it_matched(monkeypatch) -> None:
    rows = [
        _row("said", headline="Item 4 approved", decision_statement="The council approved a new skate park."),
        _row("where", headline="Item 5 approved", jurisdiction_name="Parkville"),
    ]
    _, body = _search(monkeypatch, rows, "park")
    assert {i["event_decision_id"]: i["matched_text"] for i in body["items"]} == {
        "said": "The council approved a new skate <mark>park</mark>.",
        # Only the place has the word: nothing is quoted.
        "where": None,
    }
    assert "decision_statement" not in body["items"][0]


@pytest.mark.parametrize("q", ["Pemberton", "Johnathan Pemberton", "4127", "4127 Elmwood"])
def test_a_shortened_name_or_a_hidden_address_finds_nothing(monkeypatch, q) -> None:
    said = "The permit for Johnathan Pemberton, of 4127 Elmwood Street, was deferred."
    rows = [_row(headline="Variance granted to Johnathan Pemberton", decision_statement=said)]
    _, body = _search(monkeypatch, rows, q)
    assert (body["items"], body["total"]) == ([], 0)


def test_what_we_do_show_of_that_clip_is_found_without_the_name(monkeypatch) -> None:
    rows = [_row(headline="Variance granted to Johnathan Pemberton")]
    _, body = _search(monkeypatch, rows, "variance johnathan")
    assert body["total"] == 1
    assert "Pemberton" not in str(body)
    assert body["items"][0]["matched_text"] == "<mark>Variance</mark> granted to <mark>Johnathan</mark> P."
    # The name as the site shows it finds what the site shows.
    for shown in ("johnathan p", "variance p"):
        assert _search(monkeypatch, rows, shown)[1]["total"] == 1


def _count_filtered(monkeypatch) -> list[int]:
    """How many clips each pass of the name and address filter was given."""
    sizes: list[int] = []
    real = privacy_redaction.redact_response

    async def counted(payload, *args, **kwargs):
        if isinstance(payload, list):
            sizes.append(len(payload))
        return await real(payload, *args, **kwargs)

    monkeypatch.setattr(privacy_redaction, "redact_response", counted)
    return sizes


def test_a_common_word_is_filtered_once_until_the_officials_change(monkeypatch) -> None:
    """The filter takes about a millisecond a clip: "approved" is in 871 of them, and "council" in 1,677 (29 December 2026)."""
    sizes = _count_filtered(monkeypatch)
    rows = [_row(f"d{i}", headline=f"Item {i} approved for Johnathan Pemberton") for i in range(5)]
    first = _search(monkeypatch, rows, "approved", limit=2)[1]
    assert sum(sizes) == 5 and first["total"] == 5 and "Pemberton" not in str(first)
    sizes.clear()
    assert _search(monkeypatch, rows, "approved", limit=2)[1] == first and sum(sizes) == 0
    # A record read again with other words is another record.
    assert _search(monkeypatch, [_row("d0", headline="Item 0 approved again")], "approved")[1]["items"][0]["headline"] == "Item 0 approved again"
    # With another list of officials, whose names are shown in full, every clip is judged again.
    monkeypatch.setitem(privacy_redaction._cache, "by_place", {("AL", "testville"): frozenset({"johnathan pemberton"})})
    sizes.clear()
    _search(monkeypatch, rows, "approved")
    assert sum(sizes) == 5


def test_a_word_in_the_place_or_the_body_needs_no_filter_beyond_the_page(monkeypatch) -> None:
    sizes = _count_filtered(monkeypatch)
    rows = [_row(f"d{i}", headline=f"City item {i} for Johnathan Pemberton") for i in range(9)]
    _, body = _search(monkeypatch, rows, "city council", limit=2, offset=2)
    assert body["total"] == 9 and sum(sizes) == 2
    assert [i["matched_text"] for i in body["items"]] == [f"<mark>City</mark> item {i} for Johnathan P." for i in (2, 3)]


def test_unsafe_clips_and_unsafe_sentences_are_never_found(monkeypatch) -> None:
    rows = [
        _row("bad", headline="Strip club opening approved"),
        _row("said", headline="License approved", decision_statement="The council approved a strip club."),
        _row("good", headline="Sidewalk approved"),
    ]
    _, body = _search(monkeypatch, rows, "approved")
    assert [i["event_decision_id"] for i in body["items"]] == ["good"] and body["total"] == 1


def test_a_choice_and_a_census_area_go_together(monkeypatch) -> None:
    """The Census filters of #5580 and the choices of #5589 are one query, each value bound to its own number."""
    conn = _Conn([_row()], total=2)
    body = _get(monkeypatch, conn, state="AL", block="011250101001002").json()
    (count_sql, count_params), (_, params) = conn.calls
    assert "c.state_code = $1::text" in count_sql and "mpt.block_geoid = $2::text" in count_sql
    assert count_params == ("AL", "011250101001002", DECISIONS)
    assert params == ("AL", "011250101001002", DECISIONS, 12, 0)
    assert (body["state"], body["matched_scope"], body["total"]) == ("AL", "block", 2)
    rows = [_row("d1"), _row("d2", headline="Budget approved")]
    assert _search(monkeypatch, rows, "budget", tract="01125010100")[1]["matched_scope"] == "tract"
    assert _search(monkeypatch, rows, "zebra", tract="01125010100")[1]["matched_scope"] is None


def test_words_with_no_letters_or_digits_find_nothing(monkeypatch) -> None:
    _, body = _search(monkeypatch, [_row()], "!!")
    assert (body["items"], body["total"]) == ([], 0)


def _clip(**over):
    base = {
        "headline": "Stormwater rezoning approved", "decision_statement": "Current rates stay.", "jurisdiction_name": "Mobile",
        "body_name": "City Council", "state": "Alabama", "state_code": "AL", "meeting_date": date(2026, 1, 2), "topics": [],
    }  # fmt: skip
    return SimpleNamespace(**{**base, **over})


@pytest.mark.parametrize(
    ("q", "found"),
    [
        ("water", True), ("zoning", True), ("Mobile, AL", True), ("alabama rezoning", True), ("city council", True),
        ("curr", True), ("rent", False), ("mobile budget", False), ("c", False), ("address", False),
    ],
)  # fmt: skip
def test_which_words_are_found(q, found) -> None:
    assert is_match(_clip(body_name="City Council (address removed)"), search_words(q)) is found


def test_the_text_with_more_of_the_words_is_quoted_and_the_headline_wins_a_tie() -> None:
    clip = _clip(headline="Park plan approved", decision_statement="The park plan has a new trail.")
    assert matched_text(clip, search_words("park plan")) == "<mark>Park</mark> <mark>plan</mark> approved"
    assert matched_text(clip, search_words("park trail")) == "The <mark>park</mark> plan has a new <mark>trail</mark>."
