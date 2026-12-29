"""Weekly email decision_count fallback and nightly decision_place check (#5337)."""

from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path

from core_lib.notify import editions

REPO = Path(__file__).resolve().parents[3]


def test_lines_sql_selects_decision_count():
    assert "i.decision_count" in editions.LINES_SQL


def test_place_weeks_falls_back_to_meeting_line_decision_counts():
    ed_rows = [
        {
            "jurisdiction_id": "atlanta_1304000",
            "display_name": "Atlanta, Georgia",
            "edition_kind": "place",
            "meeting_count": 6,
            "decision_count": 0,
        }
    ]
    line_rows = [
        {
            "jurisdiction_id": "atlanta_1304000",
            "section": "meetings",
            "rank_in_section": i + 1,
            "title": f"Meeting {i + 1}",
            "source_url": f"https://www.youtube.com/watch?v=abcdefghij{i}",
            "start_seconds": None,
            "occurred_on": date(2026, 12, 15),
            "from_name": "Atlanta, Georgia",
            "decision_count": n,
        }
        for i, n in enumerate([6, 4, 8, 5, 7, 3])
    ]
    pw = editions.place_weeks(ed_rows, line_rows, {}, today=date(2026, 12, 21))["atlanta_1304000"]
    assert pw.decision_count == 33


def test_place_weeks_keeps_nonzero_edition_decision_count_and_handles_missing_key():
    ed_rows = [
        {
            "jurisdiction_id": "tuscaloosa_0177256",
            "display_name": "Tuscaloosa, Alabama",
            "edition_kind": "place",
            "meeting_count": 2,
            "decision_count": 12,
        },
        {
            "jurisdiction_id": "smalltown_0100001",
            "display_name": "Smalltown, Alabama",
            "edition_kind": "place",
            "meeting_count": 1,
            "decision_count": 0,
        },
    ]
    line_rows = [
        {
            "jurisdiction_id": "tuscaloosa_0177256",
            "section": "meetings",
            "rank_in_section": 1,
            "title": "Council",
            "source_url": "https://www.youtube.com/watch?v=aaaaaaaaaaa",
            "start_seconds": None,
            "occurred_on": date(2026, 12, 15),
            "from_name": "Tuscaloosa, Alabama",
            "decision_count": 5,
        },
        {
            "jurisdiction_id": "smalltown_0100001",
            "section": "meetings",
            "rank_in_section": 1,
            "title": "Board",
            "source_url": "https://www.youtube.com/watch?v=bbbbbbbbbbb",
            "start_seconds": None,
            "occurred_on": date(2026, 12, 15),
            "from_name": "Smalltown, Alabama",
        },
    ]
    out = editions.place_weeks(ed_rows, line_rows, {}, today=date(2026, 12, 21))
    assert out["tuscaloosa_0177256"].decision_count == 12
    assert out["smalltown_0100001"].decision_count == 0


def test_dbt_singular_test_checks_item_interestingness_in_decision_place():
    path = REPO / "dbt_project" / "tests" / "assert_item_interestingness_in_decision_place.sql"
    assert path.exists(), f"missing {path}"
    sql = path.read_text(encoding="utf-8")
    assert "item_interestingness" in sql
    assert "int_civic__decision_place" in sql


# --- the privacy filter (#5551); every name here is made up ----------------------------------------------------------


class UndefinedTableError(Exception):
    """Stands in for asyncpg's error, which ``editions`` matches by name."""


class _OldServingDatabase:
    """A serving database with the editions but no decisions and no officials."""

    async def fetch(self, sql: str, *_args):
        if "event_decision" in sql or "person_government" in sql or "place_nickname" in sql:
            raise UndefinedTableError("no such table")
        if "FROM weekly_edition_item" in sql:
            return [
                {
                    "jurisdiction_id": "testville_1", "section": "decisions", "rank_in_section": 1,
                    "title": "Rental license denied for Dana Quillfeather",
                    "source_url": "https://video.example.test/1", "start_seconds": None,
                    "occurred_on": date(2026, 12, 15), "from_name": "Testville, Alabama", "jurisdiction_name": "Testville",
                }
            ]
        if "FROM weekly_edition" in sql:
            return [
                {
                    "jurisdiction_id": "testville_1", "display_name": "Testville, Alabama", "edition_kind": "place",
                    "meeting_count": 1, "decision_count": 1,
                }
            ]
        return [{"jurisdiction_id": "testville_1", "display_name": "Testville, Alabama"}]


def test_titles_are_filtered_even_where_no_decision_or_official_can_be_read():
    weeks = asyncio.run(
        editions.load_place_weeks(_OldServingDatabase(), ["testville_1"], date(2026, 12, 14), today=date(2026, 12, 21))
    )
    assert weeks["testville_1"].headline == "Rental license denied for Dana Q."


def test_a_school_boards_title_gives_no_name_at_all():
    """A resident there may be a student: the body or the government's type says school, whatever the place is called."""
    row = {
        "title": "Transfer approved for Dana Quillfeather", "from_name": "Exampleton, Alabama",
        "jurisdiction_name": "Exampleton", "state_code": "AL", "decision_statement": None,
    }
    said = {
        "neither": editions._served_title({**row, "body_name": "City Council", "jurisdiction_type": "city"}, ({}, {})),
        "body": editions._served_title({**row, "body_name": "Board of Education", "jurisdiction_type": "city"}, ({}, {})),
        "type": editions._served_title({**row, "body_name": None, "jurisdiction_type": "school_district"}, ({}, {})),
    }
    assert said == {
        "neither": "Transfer approved for Dana Q.",
        "body": "Transfer approved for [name]",
        "type": "Transfer approved for [name]",
    }


def test_every_fallback_reads_what_that_database_has():
    has = [
        ("i.decision_count" in sql, "d.decision_statement" in sql, "jurisdiction_type" in sql)
        for sql in (editions.LINES_SQL, *editions.LINES_FALLBACK_SQL)
    ]
    assert has == [
        (True, True, True), (False, True, True), (True, False, True), (False, False, True), (True, False, False),
        (False, False, False),
    ]
    for sql, (_count, sentence, context) in zip(editions.LINES_FALLBACK_SQL, has[1:], strict=True):
        assert ("event_decision" in sql) == sentence
        assert ("i.body_name" in sql) == ("j.state_code" in sql) == context


def test_a_database_without_decisions_keeps_its_decision_counts():
    asked = []

    class _Conn:
        async def fetch(self, sql, *_args):
            asked.append(sql)
            if "event_decision" in sql:
                raise UndefinedTableError("no such table")
            return [{"decision_count": 3}] if "i.decision_count" in sql else [{}]

    rows = asyncio.run(editions._fetch_lines(_Conn(), ["testville_1"], date(2026, 12, 14)))
    assert rows == [{"decision_count": 3}] and len(asked) == 3
