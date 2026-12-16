"""state_trends.json carries the published United States figure, read from the Census us:1 response (#2267)."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest
from ingestion.census.export_census_map_static import build_national_trends, build_state_trends

# Test fixtures only: made-up figures shaped like the Census API response, never served.
STATES = {"01": ("Alabama", "59609", "5074296"), "06": ("California", "91905", "39029342")}
US = {"2022": ("75149", "333287557"), "2023": ("78538", "334914895")}


def _write(acs: Path) -> None:
    for y, (inc, pop) in US.items():
        pd.DataFrame([{"NAME": "United States", "B19013_001E": inc, "us": "1"}]).to_parquet(acs / f"B19013_us_1_{y}.parquet")
        pd.DataFrame([{"NAME": "United States", "B01003_001E": pop, "us": "1"}]).to_parquet(acs / f"B01003_us_1_{y}.parquet")
        rows = [{"NAME": n, "B19013_001E": i, "state": f} for f, (n, i, _) in STATES.items()]
        pd.DataFrame(rows).to_parquet(acs / f"B19013_state_*_{y}.parquet")
        rows = [{"NAME": n, "B01003_001E": p, "state": f} for f, (n, _, p) in STATES.items()]
        pd.DataFrame(rows).to_parquet(acs / f"B01003_state_*_{y}.parquet")


def test_the_national_block_is_the_census_us_row_not_a_state_composite(tmp_path: Path) -> None:
    _write(tmp_path)
    out = build_state_trends(tmp_path, [2022, 2023])
    nat = out["national"]
    assert nat["NAME"] == "United States"
    assert nat["median_household_income"] == {"2022": 75149.0, "2023": 78538.0}
    # not the middle state, the mean of the states or a population-weighted composite
    state_vals = [float(v[1]) for v in STATES.values()]
    assert 75149.0 not in state_vals and 75149.0 != pytest.approx(sum(state_vals) / 2)
    assert nat["total_population"]["2022"] == 333287557.0  # the published total, not the sum of these two states
    # years are string keys, as in by_state, and the file round-trips as JSON
    assert list(out["by_state"]["01"]["median_household_income"]) == ["2022", "2023"]
    assert json.loads(json.dumps(out))["national"] == nat


def test_no_national_rows_means_no_national_block(tmp_path: Path) -> None:
    _write(tmp_path)
    for f in tmp_path.glob("*_us_1_*.parquet"):
        f.unlink()
    assert build_national_trends(tmp_path, [2022]) is None
    assert "national" not in build_state_trends(tmp_path, [2022])


def test_a_vintage_without_a_national_table_is_left_out_not_filled(tmp_path: Path) -> None:
    _write(tmp_path)
    (tmp_path / "B19013_us_1_2023.parquet").unlink()
    nat = build_national_trends(tmp_path, [2022, 2023])
    assert nat is not None
    assert nat["median_household_income"] == {"2022": 75149.0}
