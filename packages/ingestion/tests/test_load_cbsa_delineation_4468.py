"""The CBSA delineation reader: header found, notes skipped, codes padded (#4468)."""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest
from ingestion.census.load_cbsa_delineation import (
    CITY_HEADER,
    COUNTY_HEADER,
    county_rows,
    principal_city_rows,
)

_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"


def _col(i: int) -> str:
    return chr(65 + i)


def _xlsx(path: Path, rows: list[list[str | None]]) -> Path:
    """A minimal workbook: every text cell is an inline string, like the Census file's cells read back."""
    xml_rows = []
    for r, row in enumerate(rows, start=1):
        cells = "".join(
            f'<c r="{_col(c)}{r}" t="inlineStr"><is><t>{v}</t></is></c>'
            for c, v in enumerate(row)
            if v is not None
        )
        xml_rows.append(f'<row r="{r}">{cells}</row>')
    sheet = f'<worksheet xmlns="{_NS}"><sheetData>{"".join(xml_rows)}</sheetData></worksheet>'
    with zipfile.ZipFile(path, "w") as book:
        book.writestr("xl/worksheets/sheet1.xml", sheet)
    return path


def test_county_rows_read_under_the_header_and_stop_at_the_notes(tmp_path):
    path = _xlsx(
        tmp_path / "list1.xlsx",
        [
            ["Table with row headers in column A and column headers in row 3"],
            ["List 1. CORE BASED STATISTICAL AREAS"],
            COUNTY_HEADER,
            [
                "46220",
                None,
                None,
                "Tuscaloosa, AL",
                "Metropolitan Statistical Area",
                None,
                None,
                "Tuscaloosa County",
                "Alabama",
                "1",
                "125",
                "Central",
            ],
            [
                "10100",
                None,
                None,
                "Aberdeen, SD",
                "Micropolitan Statistical Area",
                None,
                None,
                "Edmunds County",
                "South Dakota",
                "46",
                "45",
                "Outlying",
            ],
            ["Note: The Office of Management and Budget's (OMB's) 2020 Standards ..."],
        ],
    )
    rows = county_rows(path, 2023, "https://example.test/list1")
    assert len(rows) == 2
    year, st, co, cbsa, *_rest = rows[0]
    assert (year, st, co, cbsa) == (2023, "01", "125", "46220")
    assert rows[0][7] == "metropolitan" and rows[0][12] == "central"
    assert (
        rows[1][1:3] == ("46", "045")
        and rows[1][7] == "micropolitan"
        and rows[1][12] == "outlying"
    )


def test_principal_cities_keep_the_file_order(tmp_path):
    path = _xlsx(
        tmp_path / "list2.xlsx",
        [
            CITY_HEADER,
            [
                "12060",
                "Atlanta-Sandy Springs-Roswell, GA",
                "Metropolitan Statistical Area",
                "Atlanta",
                "13",
                "04000",
            ],
            [
                "12060",
                "Atlanta-Sandy Springs-Roswell, GA",
                "Metropolitan Statistical Area",
                "Sandy Springs",
                "13",
                "68516",
            ],
            ["Source: File prepared by U.S. Census Bureau"],
        ],
    )
    rows = principal_city_rows(path, 2023, "https://example.test/list2")
    assert [(r[5], r[4]) for r in rows] == [("Atlanta", 1), ("Sandy Springs", 2)]
    assert rows[0][2:4] == ("13", "04000")


def test_a_changed_layout_is_refused(tmp_path):
    path = _xlsx(tmp_path / "list1.xlsx", [["Some other table"], ["a", "b"]])
    with pytest.raises(ValueError, match="header row not found"):
        county_rows(path, 2023, "https://example.test/list1")
