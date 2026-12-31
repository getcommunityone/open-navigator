"""What a coming meeting is about (#5889): the same words from every list of coming meetings.

The DB layer is mocked; names, dates and items are test stand-ins, not warehouse values.
"""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import asyncpg
import pytest

from api.routes import next_meetings as nm
from api.routes import town_upcoming_meetings as town
from api.routes import upcoming_meetings as um

LAST = date(2031, 3, 18)


def row(**over: Any) -> dict[str, Any]:
    base = {
        "upcoming_meeting_id": "a" * 32, "jurisdiction_id": "testville_0100001", "jurisdiction_name": "Testville",
        "place_name": "Testville", "state_code": "AL", "state": "Alabama", "item_date": date(2031, 4, 1), "item_time": "6:00 PM",
        "body_name": "City Council", "title": "City Council", "location": None, "source_url": "https://example.gov/calendar",
        "agenda_url": None, "tentative": False, "agenda_items": None, "last_meeting_date": None, "last_meeting_items": None,
    }  # fmt: skip
    return base | over


def said(r: dict[str, Any]) -> tuple[list[str], str | None, list[str]]:
    """What the three lists give for one row, which must be the same."""
    got = [
        (m.agenda_items, m.last_meeting_date, m.last_meeting_items)
        for m in (nm.shape([r])[0], town.shape([r])[0], um.placed([r])[0])
    ]
    assert got[0] == got[1] == got[2]
    return got[0]


def test_a_posted_agendas_items_are_given_and_no_last_meeting() -> None:
    r = row(agenda_url="https://example.gov/a.pdf", agenda_items=["Rezoning of the old mill"], last_meeting_date=LAST, last_meeting_items=["Paving"])
    assert said(r) == (["Rezoning of the old mill"], None, [])


def test_with_no_agenda_the_last_meetings_items_come_with_its_date() -> None:
    assert said(row(last_meeting_date=LAST, last_meeting_items=["Paving contract for Mill Road"])) == (
        [], "2031-03-18", ["Paving contract for Mill Road"],
    )  # fmt: skip


def test_nothing_held_says_nothing() -> None:
    assert said(row()) == ([], None, [])
    assert said(row(agenda_url="https://example.gov/a.pdf")) == ([], None, [])


def test_an_unsafe_item_is_left_out_and_a_last_meeting_with_none_left_is_not_mentioned() -> None:
    unsafe = "Permit for a strip club on Mill Road"
    assert said(row(agenda_url="https://example.gov/a.pdf", agenda_items=[unsafe, "Paving"])) == (["Paving"], None, [])
    assert said(row(last_meeting_date=LAST, last_meeting_items=[unsafe])) == ([], None, [])


@pytest.mark.parametrize("item", [
    "Renewal of a part-time agreement for Donnalee Roewood - Personal Property Appraiser",
    "Variance request for the home of Laura Roewood at 412 Maple Street",
])  # fmt: skip
def test_an_item_that_names_a_person_or_a_home_is_never_served(item: str) -> None:
    assert said(row(agenda_url="https://example.gov/a.pdf", agenda_items=[item, "Paving"])) == (["Paving"], None, [])
    assert said(row(last_meeting_date=LAST, last_meeting_items=[item])) == ([], None, [])


@pytest.mark.parametrize("sql", [town.UPCOMING_SQL, nm.WITH_AGENDA_SQL, um.LIST_SQL])
def test_each_list_reads_the_items_and_works_before_the_columns_are_published(sql: str) -> None:
    assert town.ABOUT in sql
    asked: list[str] = []

    class Conn:
        async def fetch(self, q: str, *_: Any) -> list[Any]:
            asked.append(q)
            if len(asked) == 1:
                raise asyncpg.exceptions.UndefinedColumnError("column does not exist")
            return [row()]

    assert len(asyncio.run(town.fetch_about(Conn(), sql))) == 1
    assert town.ABOUT not in asked[1] and "NULL::text[] AS agenda_items" in asked[1]


def test_across_the_country_a_meeting_that_says_what_it_is_about_goes_first() -> None:
    # Within two weeks only, inside a place and between places.
    first = "(agenda_items IS NULL OR item_date > current_date + 14), item_date"
    assert nm.WITH_AGENDA_SQL.count(f"ORDER BY {first}") == 2
