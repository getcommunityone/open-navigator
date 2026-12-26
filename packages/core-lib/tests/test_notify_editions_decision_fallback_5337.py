"""Weekly email decision_count fallback and nightly decision_place check (#5337)."""

from __future__ import annotations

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
