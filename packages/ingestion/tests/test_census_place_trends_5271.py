"""Tests that place_trends_<state>.json lists only vintages with real figures (#5271)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from ingestion.census.export_census_map_static import build_place_trends_for_state


def _write_place_parquet(acs_dir: Path, table: str, state: str, year: int, rows: list[dict]) -> None:
    acs_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_parquet(acs_dir / f"{table}_place_{state}_{year}.parquet", index=False)


def test_place_trends_lists_only_vintages_with_figures(tmp_path: Path) -> None:
    _write_place_parquet(
        tmp_path,
        "B19013",
        "01",
        2012,
        [{"state": "01", "place": "77256", "NAME": "Tuscaloosa city, Alabama", "B19013_001E": 38000}],
    )
    _write_place_parquet(
        tmp_path,
        "B19013",
        "01",
        2022,
        [{"state": "01", "place": "77256", "NAME": "Tuscaloosa city, Alabama", "B19013_001E": 50000}],
    )
    # A parquet present with only Census sentinel/null values must also not appear as a listed vintage.
    _write_place_parquet(
        tmp_path,
        "B19013",
        "01",
        2023,
        [{"state": "01", "place": "77256", "NAME": "Tuscaloosa city, Alabama", "B19013_001E": -666666666}],
    )

    out = build_place_trends_for_state(tmp_path, "01", [2012, 2015, 2022, 2023, 2024])
    assert out["vintages"] == ["2012", "2022"]
    assert out["byGeoid"]["0177256"]["median_household_income"]["2012"] == 38000.0
    assert out["byGeoid"]["0177256"]["median_household_income"]["2022"] == 50000.0
    # Every listed vintage must hold at least one real figure for some place.
    for vy in out["vintages"]:
        assert any(
            val is not None
            for place in out["byGeoid"].values()
            for key, series in place.items()
            if isinstance(series, dict) and key != "GEOID"
            for y, val in series.items()
            if y == vy
        ), f"listed vintage {vy} has no figures for any place"
