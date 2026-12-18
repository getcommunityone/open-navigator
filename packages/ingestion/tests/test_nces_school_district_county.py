"""#3513: the NCES school district to county relationship file parser (fixtures written for the test)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
from ingestion.nces.school_district_county import (
    LayoutError,
    main,
    parse,
    read_table,
    summarize,
    vintage_from_name,
)

# A district in two counties, one in one county, one split twice inside the same county, and junk rows.
PIPE = (
    "LEAID|NAME_LEA23|COUNTY|NAME_COUNTY23|ALAND|AWATER\n"
    "2500001|Test Regional|25017|Test County A|3000|10\n"
    "2500001|Test Regional|25021|Test County B|1000|0\n"
    "100005|Test City|01095|Test County C|500|0\n"
    "0600001|Test Unified|06067|Test County D|200|0\n"
    "0600001|Test Unified|06067|Test County D|300|0\n"
    "|No id|01001|Test County E|10|0\n"
    "0100007|Bad county|ZZ|Test County F|10|0\n"
)


def _write(tmp_path: Path, name: str, body: str) -> Path:
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return p


def test_parse_pipe_file(tmp_path: Path) -> None:
    rows = parse(
        read_table(_write(tmp_path, "grf23_lea_county.txt", PIPE)), vintage_year="2023"
    )
    by_key = {(r.district_geoid, r.county_geoid): r for r in rows}
    assert set(by_key) == {
        ("2500001", "25017"),
        ("2500001", "25021"),
        ("0100005", "01095"),  # leading zero restored
        ("0600001", "06067"),
    }
    assert by_key[("2500001", "25017")].land_area_m2 == 3000
    assert by_key[("2500001", "25017")].district_land_area_m2 == 4000
    assert by_key[("2500001", "25021")].district_land_area_m2 == 4000
    assert (
        by_key[("0600001", "06067")].land_area_m2 == 500
    )  # parts in one county are summed
    assert all(
        r.vintage_year == "2023" and r.source_url.startswith("https://nces.ed.gov/")
        for r in rows
    )
    assert summarize(rows) == {
        "rows": 4,
        "districts": 3,
        "districts_in_two_or_more_counties": 1,
    }


def test_three_digit_county_is_combined_with_the_state(tmp_path: Path) -> None:
    body = "leaid,statefp,countyfp,aland\n2500001,25,17,3000\n2500001,25,021,1000\n"
    rows = parse(
        read_table(_write(tmp_path, "lea_county_2024.csv", body)), vintage_year=None
    )
    assert [(r.district_geoid, r.county_geoid) for r in rows] == [
        ("2500001", "25017"),
        ("2500001", "25021"),
    ]


def test_a_three_digit_county_without_a_state_is_dropped_not_padded() -> None:
    df = pd.DataFrame(
        {
            "LEAID": ["2500001", "2500001"],
            "COUNTY": ["017", "25021"],
            "LANDAREA": ["1", "2"],
        }
    )
    rows = parse(df, vintage_year="2023")
    assert [r.county_geoid for r in rows] == ["25021"]


def test_vintage_suffixed_headers_are_matched() -> None:
    df = pd.DataFrame(
        {"LEAID": ["2500001"], "GEOID_COUNTY23": ["25017"], "AREALAND23": ["40"]}
    )
    (row,) = parse(df, vintage_year="2023")
    assert (row.county_geoid, row.land_area_m2) == ("25017", 40)


def test_a_file_with_no_usable_rows_stops() -> None:
    df = pd.DataFrame({"LEAID": ["2500001"], "COUNTY": ["Test County"]})
    with pytest.raises(LayoutError, match="no usable rows"):
        parse(df, vintage_year="2023")


def test_the_published_2023_file_headers_and_square_miles() -> None:
    """GRF23 as NCES publishes it: the county is in STCOUNTY, and LANDAREA is in square miles, not square metres."""
    df = pd.DataFrame(
        {
            "LEAID": ["0100001", "0100001"],
            "NAME_LEA23": ["Test District"] * 2,
            "STCOUNTY": ["01031", "01045"],
            "NAME_COUNTY23": ["Test County A", "Test County B"],
            "COUNT": ["2", "2"],
            "LANDAREA": ["23.5", "66.5"],
            "WATERAREA": ["0", "1.08"],
        }
    )
    a, b = parse(df, vintage_year="2023")
    assert (a.county_geoid, b.county_geoid) == ("01031", "01045")
    assert a.land_area_m2 == round(23.5 * 2_589_988.110336)
    assert a.district_land_area_m2 == a.land_area_m2 + b.land_area_m2


def test_excel_numbers_keep_their_codes() -> None:
    df = pd.DataFrame({"LEAID": [100005.0], "COUNTY": [1095.0], "ALAND": [12.4]})
    (row,) = parse(df, vintage_year="2023")
    assert (row.district_geoid, row.county_geoid, row.land_area_m2) == (
        "0100005",
        "01095",
        12,
    )


def test_missing_land_area_leaves_areas_null() -> None:
    df = pd.DataFrame({"LEAID": ["2500001", "2500001"], "COUNTY": ["25017", "25021"]})
    rows = parse(df, vintage_year="2023")
    assert all(r.land_area_m2 is None and r.district_land_area_m2 is None for r in rows)


def test_a_missing_county_column_stops_with_the_columns_found() -> None:
    df = pd.DataFrame({"LEAID": ["2500001"], "NAME": ["X"]})
    with pytest.raises(LayoutError, match="county.*LEAID, NAME"):
        parse(df, vintage_year="2023")


@pytest.mark.parametrize(
    ("name", "year"),
    [
        ("grf23_lea_county.xlsx", "2023"),
        ("grf23_lea_county_2024-01-05.xlsx", "2023"),
        ("EDGE_GEOCODE_2024_lea_county.txt", "2024"),
        ("relationship.csv", None),
    ],
)
def test_vintage_from_name(name: str, year: str | None) -> None:
    assert vintage_from_name(Path(name)) == year


def test_dry_run_writes_nothing(tmp_path: Path, monkeypatch) -> None:
    import ingestion.nces.school_district_county as mod

    def boom(rows):  # pragma: no cover - must not be called
        raise AssertionError("dry run must not load")

    monkeypatch.setattr(mod, "load", boom)
    assert (
        main(
            ["--file", str(_write(tmp_path, "grf23_lea_county.txt", PIPE)), "--dry-run"]
        )
        == 0
    )
    assert main(["--file", str(tmp_path / "missing.txt"), "--dry-run"]) == 2
