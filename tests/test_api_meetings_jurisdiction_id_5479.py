"""GET /api/meetings (#5479): each card carries its place's ``jurisdiction_id``, or null.

The DB layer is mocked, as in test_api_meetings_recent_unanalyzed.py.
"""

from __future__ import annotations

from typing import Any

import pytest

from api.routes import meeting_browse
from tests.test_api_meetings_recent_unanalyzed import (  # noqa: F401 — `get` is a fixture
    _analyzed,
    _Conn,
    _unanalyzed,
    get,
)

PLACE = "tuscaloosa_0177256"
# The place as `public.jurisdictions` holds it. The stand-in rows are in Alabama (analysed) and Georgia (the rest).
AL_PLACE = {"jurisdiction_id": PLACE, "name": "Tuscaloosa", "state_code": "AL"}
GA_PLACE = {"jurisdiction_id": PLACE, "name": "Bartow County", "state_code": "GA"}


def _platform(**kw) -> dict[str, Any]:
    base = _unanalyzed(video_id=None, evidence=None, evidence_label=None, evidence_start_seconds=None)
    base.update({c: None for c in meeting_browse._PF_COLS})
    base.update(pf_id="p1", pf_platform="legistar", pf_agenda_items=None, jurisdiction_id=PLACE)
    base.update(kw)
    return base


def _legs(sql: str) -> list[str]:
    """Each SELECT of the union, up to its FROM."""
    return [part.split("\n        FROM ")[0] for part in sql.split("AS analyzed,")[1:]]


def test_field_is_on_the_model() -> None:
    assert meeting_browse.MeetingCard().jurisdiction_id is None


@pytest.mark.parametrize(
    "row",
    [
        _analyzed(jurisdiction_id=None, bt_jurisdiction_id=PLACE),  # id looked up after LIMIT
        _analyzed(jurisdiction_id=PLACE),  # body_type filter, and the analyzed-only list
        _unanalyzed(jurisdiction_id=PLACE),  # transcribed, and Open Publica
        _unanalyzed(jurisdiction_id=PLACE, op_meeting_id="op1", op_url="https://example.org/m"),
        _platform(),
    ],
)
def test_item_with_a_place_carries_its_id(get, row) -> None:  # noqa: F811
    place = AL_PLACE if row["state_code"] == "AL" else GA_PLACE
    r = get(_Conn(rows=[row], total=1, places=[place]))
    assert r.status_code == 200
    item = r.json()["items"][0]
    assert item["jurisdiction_id"] == PLACE
    # The Follow button says the place's own name, from the same row as the id.
    assert item["jurisdiction_place_name"] == place["name"]


@pytest.mark.parametrize(
    "row",
    [
        _analyzed(jurisdiction_id=None, bt_jurisdiction_id=None),
        _unanalyzed(jurisdiction_id=None),
        # an unanalyzed meeting's own record decides, not the body lookup
        _unanalyzed(jurisdiction_id=None, bt_jurisdiction_id=PLACE),
        _platform(jurisdiction_id=None),
    ],
)
def test_item_without_a_place_is_null(get, row) -> None:  # noqa: F811
    conn = _Conn(rows=[row], total=1, places=[AL_PLACE])
    item = get(conn).json()["items"][0]
    assert "jurisdiction_id" in item and item["jurisdiction_id"] is None
    assert item["jurisdiction_place_name"] is None
    # No id on the page: the place table is not asked.
    assert all(sql != meeting_browse._PLACE_SQL for sql, _ in conn.calls)


def test_a_same_named_town_in_another_state_is_not_served(get) -> None:  # noqa: F811
    """Boonville, Indiana linked to Boonville, California (14 meetings on 2026-12-28): no id, so no Follow."""
    row = _analyzed(jurisdiction_name="Boonville", city="Boonville", state_code="IN", jurisdiction_id="boonville_0607512")
    other_state = {"jurisdiction_id": "boonville_0607512", "name": "Boonville", "state_code": "CA"}
    item = get(_Conn(rows=[row], total=1, places=[other_state])).json()["items"][0]
    assert item["jurisdiction_id"] is None and item["jurisdiction_place_name"] is None
    # The card itself is unchanged.
    assert item["city"] == "Boonville" and item["state_code"] == "IN"


def test_an_id_the_place_table_does_not_hold_is_not_served(get) -> None:  # noqa: F811
    item = get(_Conn(rows=[_analyzed(jurisdiction_id="gone_0000000")], total=1, places=[])).json()["items"][0]
    assert item["jurisdiction_id"] is None and item["jurisdiction_place_name"] is None


def test_a_card_with_no_state_takes_the_place_as_the_table_has_it(get) -> None:  # noqa: F811
    """827 analysed meetings carry no state on the card; the id's own place says where it is."""
    row = _analyzed(jurisdiction_name=None, city=None, state_code=None, state=None, jurisdiction_id="lake_mills_5541675")
    place = {"jurisdiction_id": "lake_mills_5541675", "name": "Lake Mills", "state_code": "WI"}
    item = get(_Conn(rows=[row], total=1, places=[place])).json()["items"][0]
    assert item["jurisdiction_id"] == "lake_mills_5541675"
    assert item["jurisdiction_place_name"] == "Lake Mills"
    assert item["city"] is None and item["state_code"] is None  # never filled in from the place


def test_a_card_that_names_another_town_is_not_served(get) -> None:  # noqa: F811
    """A "South Burlington" meeting linked to Burlington (2 meetings on 2026-12-28): no id, so no Follow."""
    row = _analyzed(jurisdiction_name="South Burlington", city="South Burlington", state_code="VT", jurisdiction_id="burlington_5010675")
    place = {"jurisdiction_id": "burlington_5010675", "name": "Burlington", "state_code": "VT"}
    item = get(_Conn(rows=[row], total=1, places=[place])).json()["items"][0]
    assert item["jurisdiction_id"] is None and item["jurisdiction_place_name"] is None


@pytest.mark.parametrize(
    ("card", "place"),
    [
        ("Garden City city", "Garden City"),  # the Census class word on the card
        ("Winthrop Town city", "Winthrop Town"),
        ("Tuscaloosa", "Tuscaloosa city"),  # or on the place
        ("Sahuarita town", "Sahuarita city"),  # the legal class varies by state: one place either way
        ("Pickens County", "Pickens County"),
        ("  tuscaloosa ", "Tuscaloosa"),
        ("City of Tuscaloosa", "Tuscaloosa"),
        ("County of Marin", "Marin County"),
        ("St. Louis", "Saint Louis city"),
        ("Cañon City", "Canon City"),
    ],
)
def test_the_same_place_under_another_wording_is_served(get, card, place) -> None:  # noqa: F811
    row = _analyzed(jurisdiction_name=card, city=None, jurisdiction_id=PLACE)
    item = get(_Conn(rows=[row], total=1, places=[{**AL_PLACE, "name": place}])).json()["items"][0]
    assert item["jurisdiction_id"] == PLACE and item["jurisdiction_place_name"] == place


@pytest.mark.parametrize(
    ("card", "place"),
    [
        ("Jackson County", "Jackson"),  # a county meeting linked to the city of the same name
        ("Jackson", "Jackson County"),  # and the reverse
        ("Burlington Township", "Burlington city"),
        ("Kansas", "Kansas City"),  # "City" with a capital is part of the name
        ("Jefferson City", "Jefferson"),
        ("kansas city", "Kansas"),  # no capital letter: can't tell which word is the class, so nothing comes off
    ],
)
def test_another_government_of_the_same_name_is_not_served(get, card, place) -> None:  # noqa: F811
    row = _analyzed(jurisdiction_name=card, city=None, jurisdiction_id=PLACE)
    item = get(_Conn(rows=[row], total=1, places=[{**AL_PLACE, "name": place}])).json()["items"][0]
    assert item["jurisdiction_id"] is None and item["jurisdiction_place_name"] is None


def test_the_governments_name_decides_when_the_card_has_one(get) -> None:  # noqa: F811
    """A county's meeting held in its seat city, linked to the city: the government named is the county, so no id."""
    row = _analyzed(jurisdiction_name="Tuscaloosa County", city="Tuscaloosa", jurisdiction_id=PLACE)
    item = get(_Conn(rows=[row], total=1, places=[AL_PLACE])).json()["items"][0]
    assert item["jurisdiction_id"] is None and item["jurisdiction_place_name"] is None


def test_the_city_is_checked_when_the_card_names_no_government(get) -> None:  # noqa: F811
    served = _analyzed(jurisdiction_name=None, city="Tuscaloosa", jurisdiction_id=PLACE)
    assert get(_Conn(rows=[served], total=1, places=[AL_PLACE])).json()["items"][0]["jurisdiction_id"] == PLACE
    other = _analyzed(jurisdiction_name=None, city="Northport", jurisdiction_id=PLACE)
    assert get(_Conn(rows=[other], total=1, places=[AL_PLACE])).json()["items"][0]["jurisdiction_id"] is None


def test_the_button_gets_the_name_a_follow_is_listed_under(get) -> None:  # noqa: F811
    """`api/routes/follows.py` lists a followed place by its display name when it has one; the card says the same."""
    place = {
        "jurisdiction_id": "louisville_2148006",
        "name": "Louisville/Jefferson County metro government (balance)",
        "display_name": "Louisville (Louisville Metro and Jefferson County)",
        "state_code": "KY",
    }
    row = _analyzed(jurisdiction_name="Louisville", city=None, state_code="KY", jurisdiction_id="louisville_2148006")
    item = get(_Conn(rows=[row], total=1, places=[place])).json()["items"][0]
    assert item["jurisdiction_id"] == "louisville_2148006"
    assert item["jurisdiction_place_name"] == "Louisville (Louisville Metro and Jefferson County)"


def test_only_the_ids_on_the_page_are_asked_for(get) -> None:  # noqa: F811
    """The stand-in place table holds two places; a page with one of them is vouched from that one row."""
    other = {"jurisdiction_id": "northport_0155200", "name": "Northport", "state_code": "AL"}
    row = _analyzed(jurisdiction_name="Northport", city=None, jurisdiction_id=PLACE)
    item = get(_Conn(rows=[row], total=1, places=[other, AL_PLACE])).json()["items"][0]
    assert item["jurisdiction_id"] is None  # Tuscaloosa's row is the one read, and the card says Northport


def test_the_list_is_served_without_ids_when_the_place_check_fails(get) -> None:  # noqa: F811
    conn = _Conn(rows=[_analyzed(jurisdiction_id=PLACE)], total=1, places=[AL_PLACE], place_error=RuntimeError("down"))
    r = get(conn)
    assert r.status_code == 200
    item = r.json()["items"][0]
    assert item["meeting_id"] == 4021
    assert item["jurisdiction_id"] is None and item["jurisdiction_place_name"] is None


def test_one_place_query_for_the_page(get) -> None:  # noqa: F811
    rows = [_analyzed(jurisdiction_id=PLACE), _analyzed(event_meeting_id=4022, jurisdiction_id=PLACE)]
    asked: list[tuple] = []
    conn = _Conn(rows=rows, total=2, places=[AL_PLACE])
    real = conn.fetch

    async def fetch(sql, *params):
        if sql == meeting_browse._PLACE_SQL:
            asked.append(params)
        return await real(sql, *params)

    conn.fetch = fetch
    items = get(conn).json()["items"]
    assert [i["jurisdiction_id"] for i in items] == [PLACE, PLACE]
    assert asked == [([PLACE],)]


@pytest.mark.parametrize("body_type", [None, "council"])
@pytest.mark.parametrize("include_openpublica", [False, True])
@pytest.mark.parametrize("place", [None, PLACE])
def test_every_union_leg_selects_the_id_in_the_same_position(body_type, include_openpublica, place) -> None:
    _, list_sql, _ = meeting_browse._recent_union_sql(
        None, None, None, include_openpublica, body_type, place,
    )
    union = list_sql.split("SELECT * FROM (", 1)[1].split(") cards", 1)[0]
    legs = _legs(union)
    assert len(legs) == 2 + 2 * bool(place) + include_openpublica
    positions = set()
    for leg in legs:
        columns = [line.strip().rstrip(",") for line in leg.splitlines() if line.strip()]
        at = [i for i, c in enumerate(columns) if c.endswith("jurisdiction_id")]
        assert len(at) == 1, columns
        # the column before it is op_url, the one after it pf_id
        assert columns[at[0] - 1].endswith("AS op_url") and columns[at[0] + 1].endswith("AS pf_id")
        positions.add(columns[at[0] + 1].split(" AS ")[1])
    assert positions == {"pf_id"}
    # without a body_type filter the analyzed card's id comes from the lookup after LIMIT
    assert ("AS bt_jurisdiction_id" in list_sql) is (body_type is None)


def test_analyzed_only_list_selects_the_id_from_the_existing_join(get) -> None:  # noqa: F811
    conn = _Conn(rows=[_analyzed(jurisdiction_id=PLACE)], total=1, places=[AL_PLACE])
    r = get(conn, {"sort": "decisions"})
    assert r.json()["items"][0]["jurisdiction_id"] == PLACE
    list_sql = conn.calls[1][0]
    assert "bt.jurisdiction_id," in list_sql
    assert list_sql.count("JOIN meeting_body_type") == 1
