"""A town's next meetings (#4400): one line per meeting, soonest first, canceled ones marked, and the empty answers.

The DB layer is mocked; names and dates are test stand-ins, not warehouse values.
"""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any, Self

import httpx
import pytest
from fastapi import FastAPI

from api.routes import town_upcoming_meetings as tum

CITY = {
    "jurisdiction_id": "testville_0100001",
    "name": "Testville",
    "jurisdiction_type": "city",
    "state_code": "AL",
}


def row(**over: Any) -> dict[str, Any]:
    base = {
        "upcoming_meeting_id": "a" * 32, "item_date": date(2031, 4, 1), "item_time": "6:00 PM", "body_name": "City Council",
        "title": "City Council Meeting", "location": "Test Hall", "source_url": "https://example.gov/cal",
        "agenda_url": None, "tentative": False, "total": 3,
    }  # fmt: skip
    return {**base, **over}


class _Conn:
    def __init__(
        self,
        place: Any = None,
        rows: list[Any] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.place, self.rows, self.error = place, rows or [], error
        self.fetched: list[tuple[str, tuple[Any, ...]]] = []

    async def fetchrow(self, sql: str, *params: Any) -> Any:
        if "meeting_participation" in sql:
            return None
        return self.place

    async def fetch(self, sql: str, *params: Any) -> Any:
        self.fetched.append((sql, params))
        if self.error:
            raise self.error
        return self.rows

    def acquire(self) -> _Conn:
        return self

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_: object) -> None:
        return None


@pytest.fixture
def get(monkeypatch):
    def _get(
        conn: _Conn, path: str, params: dict[str, Any] | None = None
    ) -> httpx.Response:
        async def pool() -> _Conn:
            return conn

        monkeypatch.setattr(tum, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(tum.router, prefix="/api")

        async def call() -> httpx.Response:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                return await client.get(path, params=params)

        return asyncio.run(call())

    return _get


def test_lists_meetings_with_the_id_the_calendar_route_takes(get) -> None:
    conn = _Conn(
        CITY,
        [
            row(),
            row(
                upcoming_meeting_id="b" * 32,
                agenda_url="https://example.gov/agenda.pdf",
                item_time=None,
                body_name=None,
                title="Design Committee",
            ),
        ],
    )
    r = get(conn, "/api/places/testville_0100001/upcoming-meetings", {"limit": 2})
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 3 and body["jurisdiction_id"] == "testville_0100001"
    first, second = body["items"]
    assert first == {
        "upcoming_meeting_id": "a" * 32, "date": "2031-04-01", "time": "6:00 PM", "body_name": "City Council",
        "title": "City Council Meeting", "location": "Test Hall", "source_url": "https://example.gov/cal",
        "agenda_url": None, "tentative": False, "canceled": False,
        "agenda_items": [], "last_meeting_date": None, "last_meeting_items": [],
    }  # fmt: skip
    assert second["time"] is None and second["body_name"] is None
    assert second["agenda_url"] == "https://example.gov/agenda.pdf"
    sql, params = conn.fetched[0]
    assert params == ("testville_0100001", 2)
    # Every posted meeting, whatever its topic (#4571).
    assert "FROM upcoming_meeting" in sql and "meeting_date >= current_date" in sql
    assert "topic" not in sql


def test_falls_back_to_topic_meetings_where_the_new_table_is_not_published(get) -> None:
    import asyncpg

    class _Old(_Conn):
        async def fetch(self, sql: str, *params: Any) -> Any:
            self.fetched.append((sql, params))
            if "FROM upcoming_meeting" in sql:
                raise asyncpg.exceptions.UndefinedTableError("relation does not exist")
            return self.rows

    conn = _Old(CITY, [row()])
    r = get(conn, "/api/places/testville_0100001/upcoming-meetings")
    assert (
        r.status_code == 200 and r.json()["items"][0]["upcoming_meeting_id"] == "a" * 32
    )
    sql, _ = conn.fetched[1]
    assert "FROM topic_upcoming" in sql and "kind IN ('meeting', 'hearing')" in sql


@pytest.mark.parametrize(
    ("title", "canceled"),
    [
        ("CANCELED - City Council Meeting", True),
        ("Canceled - Board of Appeals Hearing - 12/24/2026", True),
        ("Planning Commission (Cancelled)", True),
        # Two ways calendars write it that went unmarked (#5596).
        ("CANCELED_Economic Development Board Meeting", True),
        ("Village Council Regular Meeting Notice of Meeting Cancellation", True),
        ("Hearing on the cancellation fee schedule", False),
        ("Planning Commission Meeting", False),
    ],
)
def test_marks_a_canceled_meeting(get, title: str, canceled: bool) -> None:
    r = get(
        _Conn(CITY, [row(title=title)]),
        "/api/places/testville_0100001/upcoming-meetings",
    )
    assert r.json()["items"][0]["canceled"] is canceled


def test_none_on_record_is_an_empty_list_not_an_error(get) -> None:
    r = get(_Conn(CITY, []), "/api/places/testville_0100001/upcoming-meetings")
    assert r.status_code == 200 and r.json() == {
        "jurisdiction_id": "testville_0100001",
        "items": [],
        "total": 0,
        "participation": None,
    }


def test_unknown_place_is_404_and_a_bad_id_is_422(get) -> None:
    assert (
        get(_Conn(None), "/api/places/nowhere_0000000/upcoming-meetings").status_code
        == 404
    )
    assert (
        get(_Conn(CITY), "/api/places/bad%20id;drop/upcoming-meetings").status_code
        == 422
    )


def test_a_database_failure_is_500_and_names_no_detail(get) -> None:
    r = get(
        _Conn(CITY, error=RuntimeError("connection reset by 10.0.0.1")),
        "/api/places/testville_0100001/upcoming-meetings",
    )
    assert r.status_code == 500 and "10.0.0.1" not in r.text


def test_the_limit_is_bounded(get) -> None:
    assert (
        get(
            _Conn(CITY), "/api/places/testville_0100001/upcoming-meetings", {"limit": 0}
        ).status_code
        == 422
    )
    assert (
        get(
            _Conn(CITY),
            "/api/places/testville_0100001/upcoming-meetings",
            {"limit": 51},
        ).status_code
        == 422
    )


def test_a_venue_said_twice_is_said_once() -> None:
    assert (
        tum.clean_location("311 Test St, 311 Test St, Testville, CA")
        == "311 Test St, Testville, CA"
    )
    assert tum.clean_location("Test Hall") == "Test Hall"
    assert tum.clean_location(" , ") is None


def test_an_unsafe_title_or_board_is_never_listed(get) -> None:
    rows = [row(), row(upcoming_meeting_id="b" * 32, title="XXX adult videos Agenda"),
            row(upcoming_meeting_id="c" * 32, body_name="Online Casino")]
    r = get(_Conn(CITY, rows), "/api/places/testville_0100001/upcoming-meetings")
    assert [i["upcoming_meeting_id"] for i in r.json()["items"]] == ["a" * 32]
    assert "casino" not in r.text.lower() and "xxx" not in r.text.lower()
