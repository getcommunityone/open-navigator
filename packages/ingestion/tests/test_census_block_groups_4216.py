"""ingestion.census.block_groups (#4216): reading the boundary file. No network, no database; made-up shapes."""

from __future__ import annotations

import json

import pytest
from ingestion.census import block_groups as bg

shapefile = pytest.importorskip("shapefile")


def test_reads_a_row_per_block_group_and_skips_what_is_not_one(tmp_path) -> None:
    with shapefile.Writer(str(tmp_path / "t")) as w:
        w.field("GEOID", "C", 12)
        for geoid in ("010010201001", "01001"):
            w.poly([[[0, 0], [0, 1], [1, 1], [0, 0]]])
            w.record(geoid)
        w.null()
        w.record("010010201002")
    rows = list(bg.block_group_rows(tmp_path / "t.shp", 2025))
    assert [r[:4] for r in rows] == [("010010201001", 2025, "AL", "01001")]
    assert json.loads(rows[0][4])["type"] == "Polygon"


def test_a_missing_file_stops_before_the_database(tmp_path) -> None:
    assert bg.main(["--cache-root", str(tmp_path), "--dsn", "postgresql://nobody@127.0.0.1:1/none"]) == 2
