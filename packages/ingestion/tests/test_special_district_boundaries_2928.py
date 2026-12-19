"""Unit tests for special-district boundary loader (#2928)."""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest
import shapefile
from ingestion.special_districts.boundaries import (
    CO_DOLA_SOURCE,
    match_rate_against_census,
    normalize_district_name,
    parse_co_dola_zip,
)


def _make_co_zip(path: Path) -> Path:
    stem = path.parent / "dlall"
    with shapefile.Writer(str(stem)) as w:
        w.field("gid", "N")
        w.field("lgid", "C", 20)
        w.field("lgname", "C", 100)
        w.field("lgstatusid", "F", 10, 1)
        w.field("mail_addre", "C", 100)  # must be dropped
        w.poly([[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]])
        w.record(1, "01013", "Hyland Hills Park and Recreation District", 1.0, "123 Secret St")
        w.poly([[[2, 2], [3, 2], [3, 3], [2, 3], [2, 2]]])
        w.record(2, "01099", "Dissolved Fire Protection District", 3.0, "456 Old Rd")
        w.poly([[[4, 4], [5, 4], [5, 5], [4, 5], [4, 4]]])
        w.record(3, "01040", "Bromley Park Metropolitan District No. 2", 1.0, "789 Main St")

    with zipfile.ZipFile(path, "w") as zf:
        for ext in (".shp", ".dbf", ".shx"):
            zf.write(stem.with_suffix(ext), f"dlall{ext}")
    return path


def test_parse_co_dola_zip_filters_active_and_wraps_multipolygon(tmp_path):
    zip_path = _make_co_zip(tmp_path / "dlall.zip")
    feats = parse_co_dola_zip(zip_path)
    assert len(feats) == 2
    assert {f.source_feature_id for f in feats} == {"01013", "01040"}
    assert all(f.source == CO_DOLA_SOURCE and f.state_code == "CO" for f in feats)
    assert all(f.wkt.startswith("MULTIPOLYGON") for f in feats)
    assert all(not hasattr(f, "mail_addre") for f in feats)


@pytest.mark.parametrize(
    "left,right",
    [
        ("Hyland Hills Park and Recreation District", "Hyland Hills Park & Rec District"),
        ("Bromley Park Metropolitan District No. 2", "Bromley Park Metro District 2"),
        ("Bromley Park Metropolitan District #2", "Bromley Park Metro District 2"),
        ("Clear Creek Water and Sanitation Dist.", "Clear Creek Water & San District"),
    ],
)
def test_normalize_district_name_matches_variants(left, right):
    assert normalize_district_name(left) == normalize_district_name(right)


def test_match_rate_against_census(tmp_path):
    feats = parse_co_dola_zip(_make_co_zip(tmp_path / "dlall.zip"))
    matched, total = match_rate_against_census(
        feats,
        ["Hyland Hills Park & Rec District", "Unrelated Water District"],
    )
    assert (matched, total) == (1, 2)
