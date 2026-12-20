"""Unit tests for special-district boundary loader (#2928)."""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest
import shapefile
from ingestion.special_districts.boundaries import (
    CO_DOLA_SOURCE,
    TX_TWDB_GCD_SOURCE,
    TX_TWDB_RA_SLD_SOURCE,
    WA_DOR_SOURCE,
    match_rate_against_census,
    normalize_district_name,
    parse_co_dola_zip,
    parse_tx_twdb_gcd_zip,
    parse_tx_twdb_ra_sld_zip,
    parse_wa_dor_layer_zip,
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
        ("Brewster County Groundwater Conservation District", "Brewster County Groundwater Conservancy District"),
        ("Post Oak Savannah Groundwater Conservation District", "Post Oak Savannah GCD"),
        ("Bistone MWSD", "Bistone Municipal Water Supply District"),
        ("Lubbock County WCID #1", "Lubbock County Water Control and Improvement District 1"),
        ("Northeast Texas MWD", "Northeast Texas Mun Water District"),
        ("Gulf Coast WA", "Gulf Coast Water Authority"),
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


def _make_tx_gcd_zip(path: Path) -> Path:
    stem = path.parent / "TWDB_GCD_NOV2019"
    with shapefile.Writer(str(stem)) as w:
        w.field("DIST_NUM", "C", 10)
        w.field("GWPACODE", "N", 10)
        w.field("DISTNAME", "C", 80)
        w.poly([[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]])
        w.record("1700700", 770406, "BREWSTER COUNTY GROUNDWATER CONSERVATION DISTRICT")
        # Duplicate DIST_NUM falls back to GWPACODE so distinct districts aren't dropped
        w.poly([[[2, 2], [3, 2], [3, 3], [2, 3], [2, 2]]])
        w.record("1700700", 770407, "ANOTHER GROUNDWATER CONSERVATION DISTRICT")

    with zipfile.ZipFile(path, "w") as zf:
        for ext in (".shp", ".dbf", ".shx"):
            zf.write(stem.with_suffix(ext), f"TWDB_GCD_NOV2019{ext}")
    return path


def _make_tx_ra_sld_zip(path: Path) -> Path:
    stem = path.parent / "RA_SLD"
    with shapefile.Writer(str(stem)) as w:
        w.field("DISTRICT_I", "C", 10)
        w.field("NAME", "C", 80)
        w.field("STATUS", "C", 2)
        w.poly([[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]])
        w.record("5460000", "Lower Colorado River Authority", "A")
        w.poly([[[2, 2], [3, 2], [3, 3], [2, 3], [2, 2]]])
        w.record("9999999", "Inactive Authority", "I")

    with zipfile.ZipFile(path, "w") as zf:
        for ext in (".shp", ".dbf", ".shx"):
            zf.write(stem.with_suffix(ext), f"RA_SLD{ext}")
    return path


def test_parse_tx_twdb_gcd_zip_uses_srid_4269_and_fallback_id(tmp_path):
    feats = parse_tx_twdb_gcd_zip(_make_tx_gcd_zip(tmp_path / "GCD_Shapefiles.zip"))
    assert len(feats) == 2
    assert {f.source_feature_id for f in feats} == {"1700700", "770407"}
    assert all(f.source == TX_TWDB_GCD_SOURCE and f.state_code == "TX" and f.source_srid == 4269 for f in feats)
    assert all(f.wkt.startswith("MULTIPOLYGON") for f in feats)


def test_parse_tx_twdb_ra_sld_zip_filters_active(tmp_path):
    feats = parse_tx_twdb_ra_sld_zip(_make_tx_ra_sld_zip(tmp_path / "RA_SLD_Shapefile.zip"))
    assert len(feats) == 1
    assert feats[0].source == TX_TWDB_RA_SLD_SOURCE
    assert feats[0].source_feature_id == "5460000"
    assert feats[0].state_code == "TX"
    assert feats[0].source_srid == 4269


def _make_wa_zip(path: Path) -> Path:
    stem = path.parent / "Fir2025"
    with shapefile.Writer(str(stem)) as w:
        w.field("COUNTYNAME", "C", 20)
        w.field("COUNTYNUM", "F", 10, 1)
        w.field("DISTATTRIB", "C", 25)
        w.field("DESCRIPTIO", "C", 30)
        w.poly([[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]])
        w.record("ADAMS", 1.0, "1", "")
        w.poly([[[2, 2], [3, 2], [3, 3], [2, 3], [2, 2]]])
        w.record("GRANT", 13.0, "/3", "")
        # Ambiguous alpha code must be skipped rather than guessed
        w.poly([[[4, 4], [5, 4], [5, 5], [4, 5], [4, 4]]])
        w.record("SPOKANE", 32.0, "/10GO", "")
        # Duplicate county+number must be deduplicated
        w.poly([[[6, 6], [7, 6], [7, 7], [6, 7], [6, 6]]])
        w.record("ADAMS", 1.0, "1", "")

    with zipfile.ZipFile(path, "w") as zf:
        for ext in (".shp", ".dbf", ".shx"):
            zf.write(stem.with_suffix(ext), f"Fir2025{ext}")
    return path


def test_parse_wa_dor_layer_zip_numeric_only_and_deterministic_id(tmp_path):
    feats = parse_wa_dor_layer_zip(
        _make_wa_zip(tmp_path / "Fir2025.zip"),
        layer_code="fir",
        filename="Fir2025.zip",
        name_template="{county} County Fire Protection District {num}",
    )
    assert len(feats) == 2
    assert {f.source_feature_id for f in feats} == {"fir:01:1", "fir:13:3"}
    assert {f.district_name for f in feats} == {
        "Adams County Fire Protection District 1",
        "Grant County Fire Protection District 3",
    }
    assert all(f.source == WA_DOR_SOURCE and f.state_code == "WA" and f.source_srid == 2927 for f in feats)
    assert all(f.wkt.startswith("MULTIPOLYGON") for f in feats)
