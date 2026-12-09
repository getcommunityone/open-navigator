"""Unit tests for the 990-PF grants datamart mapping (#1074). No database needed."""
from __future__ import annotations

from ingestion.givingtuesday import load


def test_pick_pf_years_takes_three_most_recent_with_volume():
    counts = {2021: 900_000, 2022: 950_000, 2023: 940_000, 2024: 930_000, 2025: 40_000}
    # 2025 is a partial year (below the volume floor) so it is skipped.
    assert load.pick_pf_years(counts) == [2022, 2023, 2024]


def test_pick_pf_years_fewer_than_three_eligible():
    assert load.pick_pf_years({2024: 500_000, 2025: 10}) == [2024]
    assert load.pick_pf_years({}) == []


def test_map_pf_row_keeps_source_columns_and_normalises_blanks():
    row = {
        "FILEREIN": "6021122", "FILERNAME1": " THE FOUNDATION ", "FILERNAME2": "",
        "SIGOCPYAMOUN": "46383", "SIGOCPYPOGOC": "GENERAL SUPPORT",
        "SIGOCPYRBNBN1": "AMERICAN RED CROSS", "SIGOCPYRFACI": "WASHINGTON",
        "SIGOCPYRFAPC": "200065310", "SIGOCPYRFAPO": "DC", "SIGOCPYRFSTA": None,
        "TAXYEAR": "2025", "URL": "https://example.org/x.xml",
    }
    out = load.map_pf_row(row, source_file="f.csv")
    assert out["filerein"] == "006021122"  # EIN zero-padded
    assert out["filername1"] == "THE FOUNDATION"
    assert out["filername2"] is None
    assert out["sigocpyamoun"] == "46383"  # amount stays text in bronze
    assert out["sigocpyrfapo"] == "DC"
    assert out["taxyear"] == 2025
    assert out["source_file"] == "f.csv"
    assert set(out) == set(load._PF_COLS) | {"source_file"}


def test_map_pf_row_without_tax_year_is_skipped():
    assert load.map_pf_row({"FILEREIN": "123456789", "TAXYEAR": ""}, source_file="f.csv") is None


def test_row_model_matches_insert_columns():
    fields = set(load.Form990PFGrantRow.model_fields) - load._BASE_FIELDS
    assert fields == set(load._PF_COLS) | {"source_file"}
