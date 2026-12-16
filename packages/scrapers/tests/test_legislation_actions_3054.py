"""#3054: ordinance and resolution list pages read by rules in code; code links get their publisher."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from scrapers.legislation.actions import parse_date, parse_legislation_page
from scrapers.legislation.code_link import code_publisher

FIXTURE = Path(__file__).parent / "fixtures" / "legislation" / "ordinances_table.html"
SRC = "https://www.cityofexample.gov/ordinances"


def _by_number() -> dict[str, object]:
    return {a.number: a for a in parse_legislation_page(FIXTURE.read_text(encoding="utf-8"), SRC)}


def test_one_action_per_item_in_page_order_and_duplicates_dropped() -> None:
    acts = parse_legislation_page(FIXTURE.read_text(encoding="utf-8"), SRC)
    assert [(a.action_type, a.number) for a in acts] == [
        ("ordinance", "2026-14"),
        ("ordinance", "2026-15"),
        ("ordinance", "2025-88"),
        ("resolution", "2026-03"),
        ("resolution", "R-26-4"),
        ("resolution", "2025-110"),
    ]


def test_table_row_fields_are_copied_from_the_page() -> None:
    a = _by_number()["2026-14"]
    assert a.title == "Rezoning 1200 Example Street from R-1 to B-2"
    assert a.action_date == date(2026, 1, 13)
    assert a.status == "adopted"
    assert a.document_url == "https://www.cityofexample.gov/DocumentCenter/View/101/Ord-2026-14.pdf"
    assert a.source_url == SRC


def test_status_is_normalized() -> None:
    acts = _by_number()
    assert acts["2026-15"].status == "introduced"
    assert acts["2025-88"].status == "adopted"
    assert acts["2025-88"].action_date == date(2025, 9, 30)
    assert acts["2025-88"].document_url == "https://example.test/docs/2025-88.pdf"


def test_list_items_and_bare_links() -> None:
    acts = _by_number()
    r = acts["2026-03"]
    assert r.action_type == "resolution"
    assert r.title == "Authorizing a park grant application"
    assert r.action_date == date(2026, 1, 6)
    assert r.document_url == "https://www.cityofexample.gov/files/res-2026-03.pdf"
    assert acts["R-26-4"].status == "adopted" and acts["R-26-4"].action_date == date(2026, 1, 20)
    assert acts["2025-110"].title == "Setting fee schedule"
    assert acts["2025-110"].action_date is None


def test_values_appear_in_page_text() -> None:
    html = FIXTURE.read_text(encoding="utf-8")
    for a in parse_legislation_page(html, SRC):
        assert a.number in html
        if a.title:
            assert a.title in html


def test_agenda_and_navigation_are_not_actions() -> None:
    html = "<ul><li>Council Meeting Agenda - January 6, 2026</li><li><a href='/ordinances'>Ordinances</a></li></ul>"
    assert parse_legislation_page(html, SRC) == []


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("01/13/2026", date(2026, 1, 13)),
        ("2026-01-20", date(2026, 1, 20)),
        ("Sept. 30, 2025", date(2025, 9, 30)),
        ("June 3 2025", date(2025, 6, 3)),
        ("13/45/2026", None),
        ("no date", None),
    ],
)
def test_parse_date(text: str, want: date | None) -> None:
    assert parse_date(text) == want


@pytest.mark.parametrize(
    ("url", "want"),
    [
        ("https://library.municode.com/al/tuscaloosa/codes/code_of_ordinances", "municode"),
        ("https://codelibrary.amlegal.com/codes/denver/latest/overview", "american_legal"),
        ("https://ecode360.com/DO1234", "ecode360"),
        ("https://www.codepublishing.com/WA/Seattle/", "code_publishing"),
        ("https://denver.co.openlawlib.org/", "open_law_library"),
        ("https://www.cityofexample.gov/code", "self"),
        ("https://www.example.com/code", None),
        ("", None),
    ],
)
def test_code_publisher(url: str, want: str | None) -> None:
    assert code_publisher(url) == want
