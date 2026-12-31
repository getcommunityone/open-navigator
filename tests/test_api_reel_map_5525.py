"""GET /api/reels/overview and /api/reels/meetings/{id} (#5525). The DB layer is mocked: the rows are test stand-ins."""

from __future__ import annotations

import asyncio
import json
from datetime import date
from typing import Any, Self

import httpx
import pytest
from fastapi import FastAPI

from api import privacy_redaction
from api.content_safety import safe_sql
from api.reel_map_rules import find_office, may_show
from api.reel_officials import Official, officials_in_meeting
from api.routes import reel_map, reels

SAFE = safe_sql("c.headline", "c.body_name", "c.jurisdiction_name", "c.outcome")
TOWN = {"town_latitude": 42.578, "town_longitude": -71.084, "town_area": 13.157}


BAR = "Outdoor seating approved for The Test Bar and Grill"


def _row(decision_id: str = "d1", **over: Any) -> dict[str, Any]:
    return {
        "reel_id": decision_id, "kind": "decision", "topics": None, "topic_mentions": None, "matched_phrases": None,
        "event_decision_id": decision_id, "event_meeting_id": 7, "video_id": "abcdefghijk",
        "window_start_seconds": 12.5, "clip_end_seconds": 72.5, "headline": "Council approves sidewalk repairs",
        "jurisdiction_name": "Testville", "state_code": "MA", "state": "Massachusetts", "body_name": "City Council",
        "meeting_date": date(2026, 12, 1), "jurisdiction_id": "testville_2500000", "outcome": "Approved", "vote_yes": 5,
        "vote_no": 0, "decision_statement": None, "primary_theme": "Transportation and Mobility", "competing_views": None,
        "speaker_ids": None, "place_label": None, "latitude": None, "longitude": None,
        "location_is_approximate": False, **TOWN, **over,
    }  # fmt: skip


class _Conn:
    """Answers each query by a word only that query has."""

    def __init__(self, **answers: Any) -> None:
        self.answers = answers
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any) -> list[Any]:
        self.calls.append((sql, params))
        if self.answers.get("fail"):
            raise RuntimeError("down")
        for word, key in (
            ("person_government", "roster"),
            ("AS theme", "themes"),
            ("AS slug", "topics"),
            ("latest_meeting_id", "towns"),
            ("place_label", "meeting"),
            ("AS moments", "town_meetings"),
        ):
            if word in sql:
                return list(self.answers.get(key, []))
        raise AssertionError(f"a query the test does not know: {sql[:80]}")

    async def fetchval(self, sql: str, *params: Any) -> int:
        self.calls.append((sql, params))
        return self.answers.get("total", 0)

    async def fetchrow(self, sql: str, *params: Any) -> dict[str, Any]:
        self.calls.append((sql, params))
        held = self.answers.get("held", {"meetings": 0, "first_date": None, "latest_date": None})
        return {"total": self.answers.get("total", 0), **held}

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    def acquire(self) -> _Conn:
        return self


@pytest.fixture(autouse=True)
def _no_officials_load(monkeypatch: pytest.MonkeyPatch) -> None:
    async def loaded() -> None:
        return None

    monkeypatch.setattr(privacy_redaction, "ensure_officials", loaded)


def _get(monkeypatch: pytest.MonkeyPatch, conn: _Conn, path: str) -> httpx.Response:
    async def pool() -> _Conn:
        return conn

    monkeypatch.setattr(reel_map, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(reels.router, prefix="/api")
    app.include_router(reel_map.router, prefix="/api")

    async def go() -> httpx.Response:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.get(f"/api/reels/{path}")

    return asyncio.run(go())


ROSTER = [
    {"full_name": "Jim Testrell", "title": "Mayor"},
    {"full_name": "Ana B. Sample", "title": "City Councilor"},
    {"full_name": "Leo Sample", "title": "City Councilor"},
    {"full_name": "Kit Example", "title": "Community Planning Commission Member"},
]


def _views(*held_by: str, against: tuple[str, ...] = ()) -> str:
    return json.dumps({"dominant_view": {"held_by": list(held_by)}, "counter_views": [{"held_by": list(against)}]})


def test_a_meeting_serves_its_moments_with_theme_and_place(monkeypatch) -> None:
    conn = _Conn(
        meeting=[_row(headline=BAR, place_label="1 Test St, Testville, MA", latitude=42.58, longitude=-71.09), _row("d2", primary_theme=None)],
        town_meetings=[{"event_meeting_id": 7, "meeting_date": date(2026, 12, 1), "body_name": "City Council", "moments": 2}],
    )  # fmt: skip
    body = _get(monkeypatch, conn, "meetings/7").json()
    assert body["meeting"]["meeting_date"] == "2026-12-01"
    assert (body["meeting"]["latitude"], body["meeting"]["longitude"]) == (42.578, -71.084)
    first, second = body["moments"]
    assert (first["theme"], first["start_seconds"]) == ("Transportation and Mobility", 12.5)
    assert first["place"] == {"label": "1 Test St, Testville, MA", "latitude": 42.58, "longitude": -71.09, "location_is_approximate": False}
    assert (second["theme"], second["place"], second["officials"]) == (None, None, [])
    assert body["town_meetings"] == [{"event_meeting_id": 7, "meeting_date": "2026-12-01", "body_name": "City Council", "moments": 2}]
    assert all(SAFE in sql for sql, _ in conn.calls if "FROM reel c" in sql)


@pytest.mark.parametrize(
    ("over", "pinned"),
    [
        ({}, True),
        # The same street in the next town, 5 miles south.
        ({"latitude": 42.5076}, False),
        ({"latitude": None, "longitude": None}, False),
        # Nothing to check the pin against.
        ({"town_area": None}, False),
    ],
)
def test_a_road_is_pinned_only_inside_its_town(monkeypatch, over, pinned) -> None:
    row = _row(**{"place_label": "Test Street, Testville, MA", "latitude": 42.58, "longitude": -71.09, **over})
    place = _get(monkeypatch, _Conn(meeting=[row]), "meetings/7").json()["moments"][0]["place"]
    assert place["label"] == "Test Street, Testville, MA"
    assert (place["latitude"] is not None, place["longitude"] is not None) == (pinned, pinned)


@pytest.mark.parametrize(
    ("headline", "shown"),
    [
        (BAR, True),
        ("Grocery store permit approved", True),
        # Could be somebody's home: the headline's own address is masked, and the map must not give it back.
        ("Demolition order for 1 Test Street", False),
        ("Variance for a fence approved", False),
        ("Resident of 1 Test Street asks about noise", False),
        # A bank, a school and a church that are somewhere else.
        ("Demolition approved for blighted property next to the school", False),
        ("Lien placed on property over unpaid bank loan", False),
        ("Special permit approved for in-law suite near the church", False),
        ("Demolition order approved for a fire-damaged home", False),
        # Nothing says what is at the address.
        ("Special permit approved", False),
    ],
)
def test_an_address_that_could_be_a_home_is_never_served(monkeypatch, headline, shown) -> None:
    row = _row(headline=headline, place_label="1 Test Street, Testville, MA", latitude=42.58, longitude=-71.09)
    r = _get(monkeypatch, _Conn(meeting=[row]), "meetings/7")
    assert (r.json()["moments"][0]["place"] is not None) == shown
    assert ("1 Test Street" in r.text) == shown


def test_the_map_uses_the_shared_address_rule(monkeypatch) -> None:
    """#5529: one helper decides for this route and for the policy question rows."""
    row = _row(headline=BAR, place_label="1 Test Street, Testville, MA", latitude=42.58, longitude=-71.09)
    assert may_show(row)
    asked: list[tuple[Any, ...]] = []
    monkeypatch.setattr("api.reel_map_rules.address_may_show", lambda *a: bool(asked.append(a)))
    assert not may_show(row)
    assert asked == [(BAR, "1 Test Street, Testville, MA", "MA", "Testville")]


def test_the_map_hides_what_the_decisions_own_sentence_hides(monkeypatch) -> None:
    """#5543: no pin and no address when the decision's page masks one, though the headline names a business."""
    said = "The board approved outdoor seating at 1 Test Street, next to the homes on the block."
    row = _row(headline=BAR, decision_statement=said, place_label="1 Test Street, Testville, MA", latitude=42.58, longitude=-71.09)
    r = _get(monkeypatch, _Conn(meeting=[row]), "meetings/7")
    assert r.json()["moments"][0]["place"] is None
    assert "1 Test Street" not in r.text and "decision_statement" not in r.text
    said = "The permit for the house at 4127 Elmwood Road was deferred for two weeks."
    seen = _row(headline="Patio permit at 4127 Elmwood deferred two weeks", decision_statement=said)
    r = _get(monkeypatch, _Conn(meeting=[seen]), "meetings/7")
    assert r.json()["moments"][0]["headline"] == "Patio permit at (address removed) deferred two weeks"


@pytest.mark.parametrize(
    "label",
    [
        "12 Elm Street", "12 Broadway", "45 Elm Grove", "12 Elm Commons", "Twelve Elm Street", "Unit 2, 12 Elm Street",
        "Lot 5, 12 Elm Street", "The Smith Property, 12 Elm Street", "The Smith Residence", "Elm Street 12",
    ],
)  # fmt: skip
def test_a_house_number_in_any_form_is_not_a_road(label) -> None:
    home = {"latitude": 42.58, "longitude": -71.09, "headline": "Special permit approved"}
    assert not may_show(_row(place_label=f"{label}, Testville, MA", **home))


@pytest.mark.parametrize(
    "label",
    ["Main Street", "9th Avenue", "South 316th Street and 20th Avenue South", "Highway 136", "State Route 9", "I-5", "West Third Avenue"],
)  # fmt: skip
def test_a_road_is_shown_with_or_without_a_pin(label) -> None:
    assert may_show(_row(place_label=f"{label}, Testville, MA"))


def test_a_business_address_the_lookup_did_not_find_in_town_is_left_out(monkeypatch) -> None:
    # It may be misheard, and a wrong number can be somebody's home.
    for nowhere in ({}, {"latitude": 42.5076, "longitude": -71.09}):
        row = _row(headline=BAR, place_label="1 Test Street, Testville, MA", **nowhere)
        r = _get(monkeypatch, _Conn(meeting=[row]), "meetings/7")
        assert r.json()["moments"][0]["place"] is None and "1 Test Street" not in r.text


def test_the_rosters_spelling_wins_and_a_name_not_on_it_is_marked_as_heard(monkeypatch) -> None:
    views = _views("jim_testrel_mayor_testville", "councilmember_ana_sample_testville", against=("lunch_later_council_member", "exampel_council_member_testville"))
    conn = _Conn(meeting=[_row(competing_views=views), _row("d2", competing_views=views)], roster=ROSTER)
    r = _get(monkeypatch, conn, "meetings/7")
    assert r.json()["moments"][1]["officials"] == [
        {"name": "Ana B. Sample", "role": "Council member", "heard": False},
        {"name": "Exampel", "role": "Council member", "heard": True},
        {"name": "Jim Testrell", "role": "Mayor", "heard": False},
        {"name": None, "role": "Council member", "heard": False},
    ]
    assert "Lunch" not in r.text and "Testrel\"" not in r.text
    # Somebody is confirmed, so the town's roster isn't offered in their place.
    assert r.json()["roster"] == []


MAYOR = Official("Jim Testrell", "Mayor")


@pytest.mark.parametrize(
    ("slug", "expected"),
    [
        # A resident is never the official who shares the surname.
        ("testrell_resident", []),
        ("mrs_testrell", []),
        ("jim_testrell_resident", []),
        ("jim_testrell_testville", []),
        # An office with another title isn't the roster's person: the name is only as heard.
        ("testrell_police_chief", [Official("Testrell", "Police chief", True)]),
        ("testrell_council_member", [Official("Testrell", "Council member", True)]),
        # One surname, one mayor.
        ("testrell_mayor", [MAYOR]),
        ("leo_sample_council_member", [Official("Leo Sample", "Council member")]),
        # Not the office itself, staff, a candidate, a child, and the chair of a private group.
        ("sam_other_assistant_city_manager", []),
        ("sam_other_deputy_city_manager", []),
        ("jim_testrell_former_mayor", []),
        ("jim_testrell_mayoral_candidate", []),
        ("sam_other_candidate_mayor", []),
        ("sam_other_staff", []),
        ("student_mayor_jim_testrell", []),
        ("sam_other_chair_friends_of_the_library", []),
        ("sam_other_chair_first_church_testville", []),
        # The office with no name at all.
        ("mayor_testville", [Official(None, "Mayor")]),
    ],
)
def test_who_the_record_names(slug, expected) -> None:
    assert officials_in_meeting([({"dominant_view": {"held_by": [slug]}}, None)], "Testville", ROSTER) == [expected]


def test_a_record_with_no_views_or_odd_ones_names_no_one() -> None:
    odd = [(None, None), ([], "x"), ({"dominant_view": None, "counter_views": "x"}, None)]
    assert officials_in_meeting(odd, "Testville", ROSTER) == [[], [], []]
    assert find_office("") is None
    assert officials_in_meeting([(None, ["jim_testrell_mayor", "jim_testrell_mayor"])], None, ROSTER) == [[MAYOR]]


def test_the_roster_stands_in_when_no_clip_has_a_confirmed_name(monkeypatch) -> None:
    roster = [{"full_name": "Di Today", "title": "Mayor"}, {"full_name": "Di Today", "title": "Councilor"}, {"full_name": "Ed Today", "title": "Councilor"}]
    body = _get(monkeypatch, _Conn(meeting=[_row(competing_views=_views("and_snake_mayor"))], roster=roster), "meetings/7").json()
    assert body["moments"][0]["officials"] == [{"name": None, "role": "Mayor", "heard": False}]
    assert body["roster"] == [{"name": "Di Today", "role": "Mayor", "heard": False}, {"name": "Ed Today", "role": "Councilor", "heard": False}]


def test_a_meeting_without_a_playable_or_safe_clip_is_404(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(), "meetings/7").status_code == 404
    unsafe = _Conn(meeting=[_row(headline="Watch free porn videos")])
    assert _get(monkeypatch, unsafe, "meetings/7").status_code == 404
    assert _get(monkeypatch, _Conn(), "meetings/0").status_code == 422


def test_an_unsafe_clip_is_left_out_of_a_meeting(monkeypatch) -> None:
    conn = _Conn(meeting=[_row(), _row("bad", headline="Watch free porn videos")])
    assert [m["event_decision_id"] for m in _get(monkeypatch, conn, "meetings/7").json()["moments"]] == ["d1"]


def test_the_overview_counts_the_clips_the_feed_serves(monkeypatch) -> None:
    town = {
        "jurisdiction_name": "Testville", "state_code": "MA", "state": "Massachusetts", "jurisdiction_id": "testville_2500000",
        "moments": 3, "meetings": 2, "latest_meeting_id": 7, "latest_video_id": "abcdefghijk", "latest_date": date(2026, 12, 1),
    }  # fmt: skip
    topic = {"slug": "parks-funding", "name": "Parks funding", "moments": 2}
    held = {"meetings": 2, "first_date": date(2025, 1, 27), "latest_date": date(2026, 12, 1)}
    conn = _Conn(total=3, held=held, themes=[{"theme": "Parks", "moments": 2}], topics=[topic], towns=[town])
    body = _get(monkeypatch, conn, "overview").json()
    assert body == {
        "kinds": ["decision"], "places": [], "total": 3, "meetings": 2, "first_date": "2025-01-27",
        "latest_date": "2026-12-01", "themes": [{"theme": "Parks", "moments": 2}], "topics": [topic],
        "towns": [{**town, "latest_date": "2026-12-01"}],
    }  # fmt: skip
    # The feed's own total and its theme filter read the same rows with the same rules (merged into _span_sql).
    assert conn.calls[0][0] == reel_map._span_sql(reels._queries(None, None)[0])
    themes_sql = next(sql for sql, _ in conn.calls if "AS theme" in sql)
    assert reels.THEME_JOIN in themes_sql and reels.THEME_JOIN in reels._queries(None, None, "Parks")[0]
    assert all(SAFE in sql for sql, _ in conn.calls)


def test_the_overview_of_a_readers_towns_counts_only_theirs(monkeypatch) -> None:
    conn = _Conn(total=3)
    towns = ["atown_0100001", "btown_1300002"]
    answer = _get(monkeypatch, conn, "overview?place=atown_0100001&place=btown_1300002&theme=Parks&since=2026-01-01")
    body = answer.json()
    # Their own list, and the answer repeats it: no cache keeps it (#5947). One town is a page everybody sees.
    assert answer.headers["cache-control"] == "no-store"
    assert "cache-control" not in _get(monkeypatch, _Conn(), "overview?place=atown_0100001").headers
    assert body["places"] == towns
    # Every query is narrowed, and each parameter is the one its number names.
    assert len(conn.calls) == 4
    for sql, params in conn.calls:
        n = next(i for i, p in enumerate(params, 1) if p == towns)
        assert f"c.jurisdiction_id = ANY(${n}::text[])" in sql
        assert f"c.meeting_date >= ${params.index(date(2026, 1, 1)) + 1}::date" in sql
    # The clips counted are the ones the feed lists for the same towns, and the meetings and dates are of those clips.
    count_sql, _, params = reels._queries(None, towns, "Parks", since=date(2026, 1, 1))
    assert conn.calls[0] == (reel_map._span_sql(count_sql), tuple(params))


def test_a_long_list_of_places_is_refused(monkeypatch) -> None:
    many = "&".join(f"place=p{i}" for i in range(reels.MOST_PLACES + 1))
    assert _get(monkeypatch, _Conn(), f"overview?{many}").status_code == 422


def test_one_towns_clips_come_from_all_its_meetings(monkeypatch) -> None:
    rows = [_row("d2", event_meeting_id=8, competing_views=_views("jim_testrell_mayor")), _row("d1")]
    conn = _Conn(meeting=rows, roster=ROSTER)
    body = _get(monkeypatch, conn, "towns/testville_2500000?since=2026-01-01").json()
    assert [m["event_meeting_id"] for m in body["moments"]] == [8, 7]
    assert body["jurisdiction_name"] == "Testville" and body["moments"][0]["officials"][0]["name"] == "Jim Testrell"
    # A clip has a confirmed name, so the town's own list is not needed.
    assert body["roster"] == []
    sql, params = conn.calls[0]
    assert "c.jurisdiction_id = $1::text" in sql and SAFE in sql
    assert params == ("testville_2500000", ["decision"], date(2026, 1, 1))


def test_a_town_shows_no_address_that_could_be_a_home_and_no_unsafe_clip(monkeypatch) -> None:
    rows = [_row(place_label="12 Test Street", latitude=1.0, longitude=1.0, headline="Variance for a home"), _row("bad", headline="Watch free porn videos")]
    moments = _get(monkeypatch, _Conn(meeting=rows), "towns/testville_2500000").json()["moments"]
    assert [(m["event_decision_id"], m["place"]) for m in moments] == [("d1", None)]


def test_a_town_with_no_clip_is_404(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(), "towns/nowhere_0100000").status_code == 404


@pytest.mark.parametrize("path", ["overview", "meetings/7", "towns/testville_2500000"])
def test_a_failed_query_is_unavailable_not_empty(monkeypatch, path) -> None:
    assert _get(monkeypatch, _Conn(fail=True), path).status_code == 503


def test_a_homes_area_counts_as_one_property_whatever_its_label_says() -> None:
    """#5560: "An address (not shown)" has no number in it, and it still isn't pinned beside a headline that isn't about a business."""
    assert not may_show(_row(headline="Porch approved", place_label="An address (not shown)", location_is_approximate=True))
