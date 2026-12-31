"""The next meetings beside Home's feed (#5566): GET /api/meetings/next.

The DB layer is mocked; names and dates are test stand-ins, not warehouse values.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from api.routes import next_meetings as nm
from tests.test_api_town_upcoming_meetings_4400 import CITY, _Conn


def row(**over: Any) -> dict[str, Any]:
    base = {
        "upcoming_meeting_id": "a" * 32, "jurisdiction_id": "testville_0100001", "place_name": "Testville", "state_code": "AL",
        "item_date": date(2031, 4, 1), "item_time": "6:00 PM", "body_name": None, "title": "City Council Meeting",
        "agenda_url": "https://example.gov/agenda.pdf", "total": 9,
    }  # fmt: skip
    return {**base, **over}


@pytest.fixture
def get(monkeypatch):
    import asyncio

    import httpx
    from fastapi import FastAPI

    def _get(conn: _Conn, **params: Any) -> httpx.Response:
        async def pool() -> _Conn:
            return conn

        monkeypatch.setattr(nm, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(nm.router, prefix="/api")

        async def call() -> httpx.Response:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                return await client.get("/api/meetings/next", params=params)

        return asyncio.run(call())

    return _get


@pytest.mark.parametrize(
    ("title", "said"),
    [
        ("Name, Planning Commission on 2031-04-01 5:00 PM", "Planning Commission"),
        ("City Council Meeting - 4/1/2031", "City Council Meeting"),
        ("Finance Committee April 1, 2031", "Finance Committee"),
        ("  School   Board ", "School Board"),
        ("4.1.31 Regular Meeting", "Regular Meeting"),
        ("Oath of Office- 4.1.31", "Oath of Office"),
        ("4/1/2031", None),
        ("View Details", None),
        ("One Time Event", None),
        ("", None),
        (None, None),
    ],
)
def test_a_title_is_plain_words(title: str | None, said: str | None) -> None:
    assert nm.plain_title(title) == said


def test_the_board_stands_in_when_the_title_says_nothing() -> None:
    assert nm.plain_title("4/1/2031", "Library Board") == "Library Board"


def test_across_the_country_each_place_shows_once_and_there_is_no_total(get) -> None:
    rows = [
        row(),
        row(upcoming_meeting_id="b" * 32, title="Finance Committee"),
        row(upcoming_meeting_id="c" * 32, jurisdiction_id="othertown_0100002", place_name="Othertown", item_time=None),
    ]
    body = get(_Conn(rows=rows), limit=3).json()
    assert [i["place_name"] for i in body["items"]] == ["Testville", "Othertown"]
    assert body["total"] is None
    assert body["items"][0] == {
        "upcoming_meeting_id": "a" * 32, "jurisdiction_id": "testville_0100001", "place_name": "Testville", "state_code": "AL",
        "title": "City Council Meeting", "meeting_date": "2031-04-01", "start_time": "6:00 PM",
        "agenda_url": "https://example.gov/agenda.pdf", "canceled": False,
        "agenda_items": [], "last_meeting_date": None, "last_meeting_items": [],
    }  # fmt: skip
    # A time we don't hold is null, never guessed.
    assert body["items"][1]["start_time"] is None


@pytest.mark.parametrize("title", ["CANCELED - City Council", "Notice of Possible Quorum", "Bid Opening", "4/1/2031"])
def test_across_the_country_an_entry_that_is_not_a_meeting_to_go_to_is_left_out(get, title: str) -> None:
    assert get(_Conn(rows=[row(title=title)])).json()["items"] == []


def test_unsafe_text_is_left_out(get, monkeypatch) -> None:
    monkeypatch.setattr(nm, "is_unsafe", lambda *_: True)
    assert get(_Conn(rows=[row()])).json()["items"] == []


def test_a_town_shows_its_own_meetings_and_the_number_its_page_shows(get) -> None:
    rows = [row(), row(upcoming_meeting_id="b" * 32, title="CANCELED - Finance Committee"), row(upcoming_meeting_id="d" * 32, title=None)]
    body = get(_Conn(place=CITY, rows=rows), jurisdiction_id="testville_0100001").json()
    assert body["total"] == 9
    assert [(i["title"], i["canceled"]) for i in body["items"]] == [
        ("City Council Meeting", False), ("CANCELED - Finance Committee", True), (nm.UNTITLED, False),
    ]  # fmt: skip


@pytest.mark.parametrize(
    "title",
    ["HOLIDAY -- GOVERNMENT OFFICES CLOSED", "City Offices - CLOSED", "Labor Day - Administrative Offices Closed",
     "News Release - 32nd Annual Prayer Breakfast", "Bid Opening: Asphalt Paving"],
)  # fmt: skip
def test_a_day_off_or_a_news_item_on_the_calendar_is_no_meeting(get, title: str) -> None:
    conn = _Conn(place=CITY, rows=[row(title=title), row(upcoming_meeting_id="b" * 32)])
    assert [i["title"] for i in get(conn, jurisdiction_id="testville_0100001").json()["items"]] == ["City Council Meeting"]


@pytest.mark.parametrize("title", ["City Council Closed Session", "Work Session - Third Monday due to holiday", "Select Board Office Hours"])
def test_a_closed_session_or_a_moved_meeting_is_still_a_meeting(get, title: str) -> None:
    conn = _Conn(place=CITY, rows=[row(title=title)])
    assert [i["title"] for i in get(conn, jurisdiction_id="testville_0100001").json()["items"]] == [title]


def test_a_meeting_two_calendars_list_shows_once_with_its_time(get) -> None:
    again = [
        row(),
        row(upcoming_meeting_id="b" * 32, title="CITY COUNCIL MEETING", item_time=None),
        row(upcoming_meeting_id="c" * 32, item_date=date(2031, 4, 8), item_time=None),
    ]
    items = get(_Conn(place=CITY, rows=again), jurisdiction_id="testville_0100001").json()["items"]
    assert [(i["meeting_date"], i["start_time"]) for i in items] == [("2031-04-01", "6:00 PM"), ("2031-04-08", None)]


def test_what_is_left_out_of_a_town_does_not_shorten_its_list(get) -> None:
    off = [row(upcoming_meeting_id=str(n) * 32, title="City Offices Closed") for n in range(1, 5)]
    conn = _Conn(place=CITY, rows=[*off, row(), row(upcoming_meeting_id="b" * 32, title="Library Board")])
    body = get(conn, jurisdiction_id="testville_0100001", limit=2).json()
    assert [i["title"] for i in body["items"]] == ["City Council Meeting", "Library Board"]
    # The town's page counts every entry on its calendar, and Home gives that same number.
    assert body["total"] == 9


def test_a_town_with_nothing_coming_says_none(get) -> None:
    assert get(_Conn(place=CITY), jurisdiction_id="testville_0100001").json() == {"items": [], "total": 0}


def test_a_place_we_do_not_know_is_not_found(get) -> None:
    assert get(_Conn(), jurisdiction_id="nowhere_0100009").status_code == 404


def test_a_state_name_asks_for_its_code(get) -> None:
    conn = _Conn()
    assert get(conn, state_code="Alabama", limit=2).status_code == 200
    assert conn.fetched[0][1][0] == "AL"


def test_an_error_never_shows_the_query(get) -> None:
    r = get(_Conn(error=RuntimeError("SELECT secret")))
    assert r.status_code == 500 and "SELECT" not in r.text
